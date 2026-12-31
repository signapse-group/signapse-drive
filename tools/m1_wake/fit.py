"""Fit VN-SLU development prefixes. No holdout or streaming evaluation inputs."""
import os
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import hashlib
from pathlib import Path
import sys
import zipfile
import numpy as np
from temporal import SAMPLES, normalize, spectrum, train

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline_report import from_folder, parse
from pipeline_samples import instrumental
from train_wake_prefix import piper
from vn_wake import order

PIN = (
    "e22d77b19dd8863f0c3ac39bd541f3cdae24c14bca9cb4fa290666837acb90fb",
    "66f1289d84a106c3b11569b86c79d71541353f6c84e20cc25d2c0fb1889a14f0",
)
BED = "c6ee566c9979094658a2c44d4ff11f5cd9c976c0fdf76dcdc5e90eeaf42704f3"


def prepare(lab, track):
    if hashlib.sha256(track.read_bytes()).hexdigest() != BED:
        raise ValueError("Training bed only")
    bed = instrumental(track)
    specs, labels, seen = [], [], set()
    rng = np.random.default_rng(220697)

    def add(x, at, label, reps):
        # Simulate a trigger with 300 ms of history and 992 ms after onset.
        for i in range(reps):
            speed = 1. if i == 0 else rng.uniform(.83, 1.17)
            offset = 4800 if i == 0 else rng.integers(3000, 6600)
            signal = np.interp(at+(np.arange(SAMPLES)-offset)*speed, np.arange(len(x)), x, left=0, right=0)
            if i % 4 == 1:
                delay = int(rng.integers(160, 1200))
                signal[delay:] += rng.uniform(.05, .35)*signal[:-delay]
            if i % 4:
                if i % 4 == 2:
                    j = int(rng.integers(0, len(bed)-SAMPLES))
                    noise = bed[j:j+SAMPLES]
                else:
                    t = np.arange(SAMPLES)/16000
                    noise = rng.standard_normal(SAMPLES) + rng.uniform(0, 2)*np.sin(
                        2*np.pi*t*rng.uniform(60, 160)+rng.uniform(-3, 3))
                noise = noise*(np.linalg.norm(signal)/max(1e-8, np.linalg.norm(noise)))*10**(-rng.uniform(2, 24)/20)
                if i % 2:
                    # Noise begins with the recording for short clipped files.
                    noise[:max(0, int(offset-at/speed))] = 0
                signal += noise
            specs.append(spectrum(signal.astype("f")))
            labels.append(label)

    source = lab / "m15-r-humanwake"
    # Validate the two train ZIP files against the fixed R fixture hashes.
    for number, expected in enumerate(PIN, start=1):
        path = lab / f"vnslu/calls{number}.zip"
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Training fixture mismatch")
        batch = f"vnslu-calls{number}-vi-r4-opt-PREFIX-1-01"
        row = next(r for r in from_folder(source) if r["batch"] == batch)
        if row["inputSha"].lower() != expected:
            raise ValueError("VAD alignment changed")
        cases = parse(source / (batch+".txt"))[-1]
        with zipfile.ZipFile(path) as z:
            for i, (case, tag) in enumerate(zip(cases, order(number), strict=True)):
                raw = z.read(f"{i+2}.wav")[44:]
                digest = hashlib.sha256(raw).digest()
                if digest in seen or case["keyword"] != (tag == "call"):
                    raise ValueError("Duplicate waveform or annotation mismatch")
                seen.add(digest)
                x = np.frombuffer(raw, "<i2").astype("f") / 32768
                y = 0 if tag == "call" else 1 if tag == "rival" else 2
                add(x, max(0, int(case["speechStart"])), y, [55, 50, 14][y])
                # Purely internal speech after the keyword, unrelated to a fresh trigger.
                if len(x) > 39000 and tag == "call":
                    add(x, int(rng.integers(24000, len(x)-12000)), 2, 4)
        print("development", number, "unique", len(seen), flush=True)
    for name in ("dev.zip", "vkyc/dev.zip"):
        with zipfile.ZipFile(lab/name) as z:
            for i in range(len(z.namelist())//2):
                x = np.frombuffer(z.read(f"{i}.wav")[44:], "<i2").astype("f") / 32768
                active = np.flatnonzero(abs(x) > .04*np.max(abs(x)))
                if len(active):
                    add(x, int(active[0]), 2, 7)
    print("real + augmentation", np.bincount(labels), flush=True)
    from unittest.mock import patch
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    with patch.object(ort, "SessionOptions", return_value=options):
        for x, onset, y in piper(lab, rng):
            add(x, onset, y, 8)
    print("including synthetic", np.bincount(labels), flush=True)
    x = np.stack(specs)
    del specs
    for i in range(0, len(x), 128):
        x[i:i+128] = normalize(x[i:i+128])
    return x, np.array(labels)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("music", type=Path)
    args = cli.parse_args()
    lab = args.lab.resolve()
    if lab.is_relative_to(Path(__file__).resolve().parents[2]):
        cli.error("Keep assets outside the checkout")
    target = lab / "research-wake/temporal.npz"
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        raise FileExistsError(target)
    params = train(*prepare(lab, args.music))
    if not all(np.isfinite(x).all() for x in params):
        raise ValueError("Non-finite weights")
    with target.open("xb") as f:
        np.savez(f, *params)
    print("float32 bytes", sum(x.nbytes for x in params), hashlib.sha256(target.read_bytes()).hexdigest())
