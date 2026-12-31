"""ASR-only FOSD read-speech smoke test. Frozen all-evaluation subset."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tools"/"m1_r4"))
from v5 import yield_to_emulator, V4C, sha
from screen_v5 import V5
from stream_probe import words, errors
import argparse
import csv
import hashlib
import json
import numpy as np
import sherpa_onnx
import soundfile as sf

PIN = "c6d9f8f5d64619297515013238a00e4e42008aee6039adc9054109865ad60f7b"
MODELS = {"R": "cabin-r4/r4-joiner.onnx",
          "V4c": "research-r4-v4/candidate-v4c.onnx",
          "V5": "research-r4-v5/candidate-v5.onnx",
          "V6": "research-r4-v6/candidate-v6.onnx",
          "V5-ort": "research-r4-v5/candidate-v5.onnx",
          "V6-ort": "research-r4-v6/candidate-v6.onnx"}
V6 = "897ee6432fe6118f3ed4aaebb51a455701540829939e38ccce5a8a7ed5947216"
ORT = "ab7bad9ce952024afdbf3de89ad72f66a9e52a8a4d979ec001bc1e4e2a051d81"
EXTENDED = "349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734"


def load(root, variant):
    model = root/"cabin-r4"
    assets = {name:digest for digest,name in (line.split() for line in
               (ROOT/"app/src/main/assets/r4.sha256").read_text().splitlines())}
    joiner = root/MODELS[variant]
    ort = variant.endswith("-ort")
    enc = root/("r4.ort" if ort else "r4-extended.onnx")
    if (sha(joiner) != {"R":assets["r4-joiner.onnx"],"V4c":V4C,"V5":V5,"V6":V6}[variant.removesuffix("-ort")]
            or sha(enc) != (ORT if ort else EXTENDED)
            or any(sha(model/name) != assets[name] for name in ("r4-decoder.onnx","tokens.txt"))
            or sherpa_onnx.__version__ != "1.13.8"):
        raise ValueError("ASR assets changed")
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(enc), decoder=str(model/"r4-decoder.onnx"), joiner=str(joiner),
        tokens=str(model/"tokens.txt"), num_threads=1,
        decoding_method="modified_beam_search", max_active_paths=16)


def resample(x, rate):
    if x.ndim != 1 or not np.isfinite(x).all() or not x.any():
        raise ValueError("Invalid mono input")
    if rate == 16000:
        return x
    if rate != 48000:
        raise ValueError("Unexpected source rate")
    # Linear-phase lowpass at 7.3 kHz before decimating, delay compensated.
    t = np.arange(-96,97)
    h = np.sinc(14600/48000*t)*np.kaiser(len(t), 8.6)
    return np.convolve(x, h/h.sum(), mode="same")[::3].astype("f")


def run(root, variant):
    folder = root/"research-data-v6"
    manifest = folder/"manifest-v2.json"
    if root.is_relative_to(ROOT) or folder.resolve().parent != root or sha(manifest) != PIN:
        raise ValueError("External pinned Lab required")
    rows = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if len(rows)!=37 or len({r["sha256"] for r in rows})!=37:
        raise ValueError("Repeated or incomplete data")
    yield_to_emulator()
    rec = load(root, variant)
    seen, stats = set(), {}
    targets = {"mở nhạc","tắt nhạc","dừng nhạc"}
    for row in rows:
        clip = folder/f"clip-{row['index']}.mp3"
        if sha(clip) != row["sha256"]:
            raise ValueError("Wrong MP3")
        x = resample(*sf.read(clip, dtype="float32"))
        key = hashlib.sha256(x.tobytes()).digest()
        if key in seen:
            raise ValueError("Repeated decoded recording")
        seen.add(key)
        ref = words(row["reference"])
        if not ref or " ".join(ref) in targets:
            raise ValueError("Invalid control label")
        noise = np.random.default_rng(65000+row["index"]).standard_normal(len(x)).astype("f")
        noise *= np.linalg.norm(x)/np.linalg.norm(noise)/np.sqrt(10)
        for mode, audio in (("clean",x), ("noise10",x+noise)):
            yield_to_emulator()
            stream = rec.create_stream()
            stream.accept_waveform(16000, np.pad(audio, (1600 if len(x)<=32000 else 0,0)))
            rec.decode_stream(stream)
            got = words(stream.result.text)
            s = stats.setdefault((mode,row["group"]), dict.fromkeys(
                "cases samples words errors exact musicError".split(),0))
            s["cases"] += 1
            s["samples"] += len(audio)
            s["words"] += len(ref)
            s["errors"] += errors(ref,got)
            s["exact"] += int(got == ref)
            s["musicError"] += int(" ".join(got) in targets)
    for (mode, group), counts in sorted(stats.items()):
        yield dict(model=variant, mode=mode, group=group, **counts, manifest=PIN)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("variant", choices=MODELS)
    args = parser.parse_args()
    results = list(run(args.lab.resolve(),args.variant))
    out = csv.DictWriter(sys.stdout, list(results[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(results)
