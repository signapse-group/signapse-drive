"""PC shadow verifier with held-out takes. Never grants action or skips confirmation.

Run venv/Scripts/python tools/m1_music/safety.py LAB. First put dong_cua.zip from
https://github.com/nmnhut/vkyc-data/tree/79fecf4d6b988cd09b2fc64132664eb722ce255c/recordings
in LAB/research-safety. Reports contain aggregate counts only.
"""
import argparse
import csv
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import re
import zipfile

from study import (BED, FILES, PRIMARY, ALTERNATE, TOOLS, acoustic, features, instrumental,
                   np, read_model, scores, sha, train)
from compare_music import relative_floor
from vkyc import OUTSIDE, collect
from pipeline_samples import PAIRS, NEGATIVES, CHALLENGE, PROMPTS
import soundfile as sf

DOOR = "72deab31f87e26c3901988b8d8584c641ae918571df188b1b28924d6f2359f8a"
HOLD = "8c22ef9cd389121abbb00f505e6e9d8bf83efce31b9da64bbe0195faffc44c8a"
SEED = 330519


def recordings(lab):
    root = lab/"vkyc"
    pins = dict(FILES, **OUTSIDE, dong_cua=("", DOOR))
    sources = {k: (root if k != "dong_cua" else lab/"research-safety")/(k+".zip") for k in pins}
    if any(sha(p) != pins[k][1] for k, p in sources.items()):
        raise ValueError("Unpinned recordings")
    pools = [set(collect(root, k, v[1])) for k, v in FILES.items()]
    ordered = sorted(set.intersection(*pools), key=lambda s: hashlib.sha256(s.encode()).digest())
    if len(ordered) != 184 or len(set.union(*pools)) != 214:
        raise ValueError("Unexpected speaker inventory")
    # Same 35/3 train/validation speakers as R4. Test only unused takes
    # from the last 48 of the 160 protected non-dev speakers.
    splits = {"train": set.union(*pools)-set(ordered[:176]+ordered[181:]),
              "validation": set(ordered[181:]), "test": set(ordered[128:176])}
    seen = {}
    for i, (key, source) in enumerate(sources.items()):
        with zipfile.ZipFile(source) as z:
            for name in sorted(z.namelist()):
                m = re.fullmatch(rf"{key}/([0-9]{{3}})_[0-9a-f]{{24}}\.wav", name)
                if not m:
                    continue
                x, rate = sf.read(io.BytesIO(z.read(name)), dtype="int16")
                if rate != 16000 or x.ndim != 1 or not 320 <= len(x) <= 192000 or not x.any():
                    raise ValueError("Invalid PCM")
                digest = hashlib.sha256(x.astype("<i2").tobytes()).digest()
                if digest in seen:
                    if seen[digest] != (m[1], key):
                        raise ValueError("Cross-speaker or conflicting duplicate")
                    continue
                seen[digest] = m[1], key
                for split, ids in splits.items():
                    if m[1] in ids:
                        yield split, m[1], key, min(i, 2), x.astype(float)/32768


def simulated(lab):
    import onnxruntime as ort
    from piper_tts import PiperVoice, SynthesisConfig
    from piper_tts.config import PiperConfig
    prompts = {
        "near": ("mở nhái", "mở nhá", "tắt nhám", "tắc nhánh", "tắt nhá", "tắt nhang"),
        "negation": ("xe ơi đừng mở nhạc", "không được mở nhạc", "đừng tắt nhạc nhé",
                     "không cần tắt nhạc đâu", "tôi chưa bảo mở nhạc", "đừng có mở nhạc lên"),
        "talk": ("anh vừa bảo tắt nhạc à", "chị mở nhạc gì thế", "chuyện mở nhạc nói sau",
                 "lúc nãy ai tắt nhạc", "xe này tự mở nhạc à", "tối qua quên tắt nhạc"),
    }
    model = lab/"vi_VN-vais1000-medium.onnx"
    cfg = model.with_suffix(".onnx.json")
    if (sha(model) != "0567643f67b8329a46b3f0b549befc58e1e7e21ef558677768068d23a41d8471"
            or sha(cfg) != "19240ab1eb13e5eb9c7dd00f9d1de5db08ff88d591c5008cbd24f1a25f51e13a"):
        raise ValueError("Unexpected Piper assets")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    engine = ort.InferenceSession(str(model), opts, providers=["CPUExecutionProvider"])
    voice = PiperVoice(session=engine, config=PiperConfig.from_dict(json.loads(cfg.read_text("utf8"))))
    for group, texts in prompts.items():
        for text in texts:
            if text in PAIRS + CHALLENGE + NEGATIVES + PROMPTS:
                raise ValueError("Duplicate negative")
            for speed in (.85, 1.15):
                c = SynthesisConfig(length_scale=speed, noise_scale=0., noise_w_scale=0.)
                x = np.frombuffer(b"".join(y.audio_int16_bytes for y in voice.synthesize(text, c)), "<i2")
                yield group, 2, np.interp(np.arange(0,len(x),voice.config.sample_rate/16000), np.arange(len(x)), x)/32768


def variants(x, bed, rng):
    yield "clean", x
    start = rng.integers(len(bed))
    bg = bed[(start+np.arange(len(x))) % len(bed)]
    for db in (10, 0):
        mix = x + bg * (np.linalg.norm(x)/np.linalg.norm(bg))*10**(-db/20)
        yield f"music{db}", mix / max(1., abs(mix).max())
    echo = x.copy()
    for delay, gain in [(640,.35), (1536,-.25)]:
        echo[delay:] += gain*x[:-delay]
    yield "echo", echo/max(1., abs(echo).max())
    # Simulated band-limited radio speech, not a recording of an actual broadcast.
    n = np.arange(-48,49)
    kernel = (.425*np.sinc(.425*n)-.0375*np.sinc(.0375*n))*np.hanning(len(n))
    yield "radio", np.tanh(2*np.convolve(x, kernel, mode="same"))


def evaluate(lab):
    train_path, = lab.glob("music-36s-*.wav")
    hold_path, = lab.glob("music-24s-*.wav")
    paths = lab/"music-veto.f32", lab/"music-veto-bed.f32"
    if list(map(sha, (train_path, hold_path, *paths))) != [BED, HOLD, PRIMARY, ALTERNATE]:
        raise ValueError("Changed assets")
    a, b = map(read_model, paths)
    music, held = map(instrumental, (train_path, hold_path))
    rng = np.random.default_rng(SEED)
    x, y, speakers, counts, challenge = [], [], {}, {}, []
    used = set()
    for split, speaker, key, target, raw in recordings(lab):
        if split == "test":
            # Keep the first take out of this trial except for the new class.
            if (speaker, key) not in used:
                used.add((speaker, key))
                if key != "dong_cua":
                    continue
        speakers.setdefault(split,set()).add(speaker)
        count = counts.setdefault(split, [0]*5)
        count[target] += 1
        count[3] += key == "dong_cua"
        count[4] += len(raw) < 16000
        if split == "train":
            for _, signal in variants(raw, music, rng):
                x.append(acoustic(signal))
                y.append(target)
        else:
            challenge.append((split, "door" if key=="dong_cua" else ("music" if target<2 else "device"),
                              target, raw))
    for split, count in counts.items():
        print(split, len(speakers[split]), count, flush=True)
    if sum(map(len,speakers.values())) != len(set.union(*speakers.values())):
        raise ValueError("Speaker overlap")
    params = train(np.asarray(x),np.asarray(y))
    path = lab/"research-safety/guard.f32"
    data = b"".join(v.astype("<f4").tobytes() for v in params)
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Existing guard differs")
    print("guard",sha(path),flush=True)
    guard = read_model(path)
    challenge.extend(("piper", *item) for item in simulated(lab))
    stats = {}
    for split, group, target, raw in challenge:
        for mode, signal in variants(raw, held, rng):
            row = stats.setdefault((split,group,mode), dict.fromkeys(
                "n baselineCorrect guardCorrect baselineWrong guardWrong pairedCorrect pairedWrong".split(), 0))
            row["n"] += 1
            f = features(signal)[None]
            floor = relative_floor(signal)
            p, q = scores(f, a)[0,:2], scores(f, b)[0,:2]
            baseline, alternate = (q,p) if floor >= .2 else (p,q)
            g = scores(acoustic(signal)[None], guard)[0,:2]
            # Count support only. R and the guard share some training speakers.
            extra = (baseline < .8) & (alternate >= .8) & (g >= .995)
            for k, flag in [("baseline", baseline>=.8), ("guard", g>=.8), ("paired",extra)]:
                row[k+"Correct"] += int(target < 2 and flag[target])
                row[k+"Wrong"] += int(any(hit and i != target for i, hit in enumerate(flag)))
    output = lab/"research-safety/screen.csv"
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["split","group","mode",*row])
    for key, values in sorted(stats.items()):
        writer.writerow([*key,*values.values()])
    if not output.exists():
        with output.open("x", newline="") as f:
            f.write(out.getvalue())
    if output.read_text() != out.getvalue():
        raise ValueError("Existing report differs")
    if any(v["pairedWrong"] for v in stats.values()):
        raise SystemExit("Rejected: extra wrong support")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    lab = cli.parse_args().lab.resolve()
    if lab.is_relative_to(TOOLS.parent) or (lab/"research-safety").resolve().parent != lab:
        cli.error("Use a private external lab")
    if os.name == "nt":
        dll = ctypes.WinDLL("kernel32")
        handle = ctypes.c_void_p(-1)
        mask = ctypes.c_size_t(1 << int(os.environ.get("M1_MUSIC_CPU","0")))
        if not dll.SetPriorityClass(handle, 0x40) or not dll.SetProcessAffinityMask(handle, mask):
            raise OSError("Cannot set CPU limit")
    evaluate(lab)
