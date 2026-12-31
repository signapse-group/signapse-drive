"""Offline research only: adapt selected Cabin R4 joiner columns on real VKYC.

Inputs are pinned local assets. No torch checkpoint, pickle, network or app writes.
"""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
if os.name == "nt":
    import ctypes
    kernel = ctypes.WinDLL("kernel32")
    handle = ctypes.c_void_p(-1)
    mask = int(os.environ.get("DRIVE_R4_AFFINITY", "1"))
    if (mask <= 0 or not kernel.SetPriorityClass(handle, 0x40)
            or not kernel.SetProcessAffinityMask(handle, ctypes.c_size_t(mask))):
        raise OSError("CPU affinity or idle priority unavailable")

import argparse
import hashlib
import io
from pathlib import Path
import re
import sys
import zipfile

import numpy as np
import soundfile as sf
import onnxruntime as ort
import kaldi_native_fbank as knf
import sentencepiece

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vkyc import FILES, collect

REPO = Path(__file__).resolve().parents[2]
BPE = "289dbb44527c13c419ae3a4d8ce6a349f01a97f8777e69934a77e3692d2f10db"
TARGET = np.array([468, 1164, 1499])  # word pieces for two music commands


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def paths(lab):
    lab = lab.resolve()
    work = lab / "research-r4"
    model = lab / "cabin-r4"
    if any(p.resolve().is_relative_to(REPO) for p in (work, lab, model)):
        raise ValueError("Use a private lab outside the project")
    for line in (REPO / "app/src/main/assets/r4.sha256").read_text().splitlines():
        h, name = line.split()
        if sha(model / name) != h:
            raise ValueError("Mismatched R4 files")
    if sha(work / "bpe.model") != BPE:
        raise ValueError("Unexpected tokenizer")
    return work, model


def corpus(lab):
    folder = lab / "vkyc"
    if not all((folder / (k+".zip")).is_file() for k in FILES):
        raise ValueError("Prepare VKYC first")
    first = [set(collect(folder, k, v[1])) for k, v in FILES.items()]
    ordered = sorted(set.intersection(*first), key=lambda s: hashlib.sha256(s.encode()).digest())
    if len(ordered) != 184 or len(set.union(*first)) != 214:
        raise ValueError("Unexpected speaker split")
    # Exclude all 176 R speakers, including dev. Keep last three complete
    # speakers for validation only. Train on the other 35 speakers.
    excluded = set(ordered[:176])
    validation = set(ordered[181:])
    seen = {}
    for k, (text, _) in FILES.items():
        with zipfile.ZipFile(folder / f"{k}.zip") as z:
            for name in sorted(z.namelist()):
                m = re.fullmatch(rf"{k}/([0-9]{{3}})_[0-9a-f]{{24}}\.wav", name)
                if not m:
                    continue
                x, rate = sf.read(io.BytesIO(z.read(name)), dtype="int16")
                if rate != 16000 or x.ndim != 1 or not 320 <= len(x) <= 192000 or not x.any():
                    continue
                digest = hashlib.sha256(x.astype("<i2").tobytes()).digest()
                if digest in seen and seen[digest] != (m[1], text):
                    raise ValueError("Conflicting or cross-speaker duplicate")
                if digest in seen:
                    continue
                seen[digest] = m[1], text
                if m[1] not in excluded:
                    yield m[1] in validation, text, x.astype("f") / 32768


def session(path):
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def fbank(x):
    cfg = knf.FbankOptions()
    cfg.frame_opts.dither = 0
    cfg.frame_opts.snip_edges = False
    cfg.mel_opts.num_bins = 80
    cfg.mel_opts.high_freq = -400
    extractor = knf.OnlineFbank(cfg)
    extractor.accept_waveform(16000, x.tolist())
    extractor.input_finished()
    return np.stack([extractor.get_frame(n) for n in range(extractor.num_frames_ready)])


def validate_row(row, dev, target):
    t, u, channels = row["h"].shape
    if (u != len(target)+1 or channels != 512 or t < u
            or row["blank"].shape != (t, u) or row["emitted"].shape != (t, u-1)
            or row["selected"].shape != (t, u, len(TARGET)) or row["other"].shape != (t, u)
            or not np.array_equal(row["target"], target) or bool(row["dev"]) != dev
            or any(not np.isfinite(x).all() for x in row.values())):
        raise ValueError("Changed cache, tokenizer or speaker split")


def contrasts(lab):
    import json
    from piper_tts import PiperVoice, SynthesisConfig
    from piper_tts.config import PiperConfig
    from pipeline_samples import PAIRS, CHALLENGE, NEGATIVES, PROMPTS
    # Keep these separate from every evaluation utterance. No source recording
    # or transcript from the negative fixture archives is loaded here.
    prompts = (
        "mở nhầm", "mở nhanh", "mở nhẹ", "mở nắp", "mở nhang", "mở nhánh",
        "mở nhựa", "mở nhịp", "mở nháp", "mở ngăn", "mở nhóm", "mở nhẫn",
        "tắt ngay", "tắt nhanh", "tắt máy", "tắt mạng", "tắt nắng", "tắt nhẹ",
        "tắt nguồn", "tắt nhóm", "tắt nhầm", "tác nhân", "tách nhóm", "tắc nghẽn",
        "nốt nhạc", "chất nhạc", "màu nhạc", "gu nhạc", "bản nhạc", "học nhạc",
        "nhạc nhẹ", "nhạc hay", "nhạc trẻ", "nhạc nền", "hết nhạc", "mất nhạc",
    )
    if set(prompts).intersection(PAIRS + CHALLENGE + NEGATIVES + PROMPTS):
        raise ValueError("Repeated phrase in a test set")
    model = lab / "vi_VN-vais1000-medium.onnx"
    cfg = model.with_suffix(".onnx.json")
    if (sha(model) != "0567643f67b8329a46b3f0b549befc58e1e7e21ef558677768068d23a41d8471"
            or sha(cfg) != "19240ab1eb13e5eb9c7dd00f9d1de5db08ff88d591c5008cbd24f1a25f51e13a"):
        raise ValueError("Unexpected local synthesis files")
    v = PiperVoice(session=session(model), config=PiperConfig.from_dict(json.loads(cfg.read_text(encoding="utf8"))))
    for text in prompts:
        for speed in (.80, .97, 1.15, 1.36):
            opts = SynthesisConfig(length_scale=speed, noise_scale=0., noise_w_scale=0.)
            x = np.frombuffer(b"".join(c.audio_int16_bytes for c in v.synthesize(text, opts)), "<i2")
            if not x.any():
                raise ValueError("Empty contrast")
            data = np.interp(np.arange(0, len(x), v.config.sample_rate/16000), np.arange(len(x)), x)
            yield False, text, data.astype("f")/32768


def prepare(lab, negatives=False):
    work, model = paths(lab)
    encoder, decoder, joiner = [session(model / f"r4-{part}.onnx") for part in ("encoder", "decoder", "joiner")]
    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(work / "bpe.model"))
    vocab = (model / "tokens.txt").read_text(encoding="utf8").splitlines()
    for key, (phrase, _) in FILES.items():
        for tok in tokenizer.encode(phrase.upper()):
            if tok < 3 or vocab[tok] != f"{tokenizer.id_to_piece(tok)} {tok}":
                raise ValueError("Token mismatch")
    cache = work / ("contrast-v1" if negatives else "lattice-v2")
    cache.mkdir(exist_ok=True)
    # Finish collision checks before writing a training example.
    rows = list(contrasts(lab) if negatives else corpus(lab))
    counts = [0, 0]
    for index, (dev, phrase, raw) in enumerate(rows):
        counts[int(dev)] += 1
        file = cache / f"{index:04}.npz"
        target = np.array(tokenizer.encode(phrase.upper()), dtype=np.int64)
        if not len(target) or target.min() < 3:
            raise ValueError("Incomplete BPE coverage")
        if file.exists():
            with np.load(file, allow_pickle=False) as f:
                validate_row(dict(f), dev, target)
            continue
        x = np.pad(raw, (1600 if len(raw) <= 32000 else 0, 0))
        feats = fbank(x)
        enc, length = encoder.run(None, {"x": feats[None], "x_lens": np.array([len(feats)], np.int64)})
        enc = enc[0, :int(length[0])]
        if len(enc) <= len(target):
            raise ValueError("Insufficient frames for alignment")
        history = np.concatenate(([-1, 0], target)).astype(np.int64)
        states = np.stack([history[i:i+2] for i in range(len(target)+1)])
        dec, = decoder.run(None, {"y": states})
        h = np.tanh(enc[:, None, :] + dec[None, :, :])
        logits, = joiner.run(None, {"encoder_out": np.repeat(enc, len(dec), axis=0),
                                  "decoder_out": np.tile(dec, (len(enc), 1))})
        logits = logits.reshape(len(enc), len(dec), -1)
        # Keep exact log partition for all frozen vocabulary entries.
        selected = logits[:, :, TARGET]
        blank = logits[:, :, 0]
        emitted = logits[:, np.arange(len(target)), target]
        logits[:, :, TARGET] = -np.inf
        mx = logits.max(axis=2)
        other = mx + np.log(np.exp(logits-mx[:, :, None]).sum(axis=2))
        tmp = file.with_suffix(".tmp")
        with tmp.open("wb") as out:
            np.savez(out, h=h, target=target, blank=blank, emitted=emitted, selected=selected, other=other, dev=dev)
        tmp.replace(file)
        if index % 50 == 0:
            print("Prepared", index+1, "of", len(rows), flush=True)
    print("Train / development", counts, flush=True)
    if counts != ([144, 0] if negatives else [366, 89]) or len(list(cache.glob("*.npz"))) != len(rows):
        raise ValueError("Mixed cache")
    (cache / "complete").write_text(str(len(rows)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--negatives", action="store_true")
    args = cli.parse_args()
    prepare(args.lab.resolve(), args.negatives)
