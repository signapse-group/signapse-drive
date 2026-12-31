"""Sequential PC screening on the exact R streams. Read labels only after inference."""
import os
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import csv
import hashlib
from pathlib import Path
import re
import sys
import time
import unicodedata
import zipfile
import numpy as np

from temporal import SAMPLES, HOP, STEPS, STRIDE, spectrum, normalize, network

REPO = Path(__file__).resolve().parents[2]
RATE = 16000
STEP = HOP * STRIDE
LIMIT = .97


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def recognizer(lab):
    import sherpa_onnx
    if sherpa_onnx.__version__ != "1.13.8":
        raise ValueError("Use the Lab version of sherpa-onnx")
    folder = lab / "sherpa-onnx-zipformer-vi-int8-2025-04-20"
    encoder = lab/"EXTENDED.onnx"
    if digest(encoder) != "6d1cdfc4095c74ec87a656b1c808c23f5c3917f1e9ad4b9e3be5aa36044ab887":
        raise ValueError("Unexpected VI encoder")
    paths = {}
    for line in (REPO/"app/src/main/assets/models.sha256").read_text().splitlines():
        pin, name = line.split()
        if name.startswith(("decoder-", "joiner-", "tokens.")):
            if digest(folder/name) != pin:
                raise ValueError("Unexpected VI file")
            paths[re.split("[-.]", name)[0]] = str(folder/name)
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(encoder), num_threads=1, decoding_method="greedy_search", **paths)


def confirm(rec, x):
    stream = rec.create_stream()
    stream.accept_waveform(RATE, x)
    rec.decode_stream(stream)
    text = unicodedata.normalize("NFC", stream.result.text.lower())
    return re.findall(r"[^\W_]+", text)[:3] == ["trợ", "lý", "ơi"]


def scores(x, params):
    mu, sd, *p = params
    # Chunking bounds memory. Each row only sees its own 1.292 s, with an 80 ms hop.
    for start in range(0, len(x)-SAMPLES+1, 128*STEP):
        bands = spectrum(x[start:start+127*STEP+SAMPLES])
        windows = np.lib.stride_tricks.sliding_window_view(bands, STEPS, axis=0)[::STRIDE].swapaxes(1, 2)
        features = (normalize(windows)-mu)/sd
        yield from network(features, p)[0][:, 0]


def quiet_entry(x, onset):
    # Require a separate onset. Compare the strongest 100 ms in the preceding
    # 1.5 s, except the final 100 ms, to the loudest post-onset 100 ms.
    if onset < 4800:
        return False
    history = x[onset-1600-min(14, onset//1600-1)*1600:onset-1600]
    peak = np.square(x[onset:onset+16000]).reshape(10, -1).mean(1).max()
    return np.square(history).reshape(-1, 1600).mean(1).max()*5 < peak


def detect(x, muted, params, rec, legacy=False, shorter=False):
    posterior = np.asarray(list(scores(x, params)))
    if not np.isfinite(posterior).all():
        raise ValueError("Bad confidence")
    stats = dict(proposals=0, checks=0, rechecks=0)
    events = []
    next_at = 0
    for k in np.flatnonzero(posterior >= LIMIT):
        # Choose an alignment over a bounded 240 ms interval before ASR runs.
        index = int(k + np.argmax(posterior[k:k+4]))
        start = index * STEP
        onset = start + 4800
        end = onset + 28000
        if onset < next_at or end > len(x):
            continue
        # Optional second experiment: retain 1.5 s in quiet_entry but only
        # send 800 ms of that history to both ASR confirmations.
        begin = max(0, onset-(12800 if legacy or shorter else 24000))
        if muted is not None and muted[begin//160:(end+159)//160].any():
            continue
        stats["proposals"] += 1
        next_at = onset + 16000
        if not legacy:
            # A one-hop spike is insufficient even with high ASR confidence.
            if (k+1 >= len(posterior) or posterior[k+1] < LIMIT or
                    not quiet_entry(x, onset)):
                continue
        elif onset >= 9600:
            lead = x[onset-9600:onset-1600]
            power = np.square(x[onset:onset+16000]).reshape(10, -1).mean(1)
            if 4*np.mean(lead*lead) >= power.max():
                continue
        stats["checks"] += 1
        next_at = end
        if not confirm(rec, x[begin:end-3200]):
            continue
        stats["rechecks"] += 1
        if confirm(rec, x[begin:end]):
            events.append(onset)
            next_at = end + RATE
    return events, stats


def stream(path, row, model, rec, legacy=False, shorter=False):
    name = row["block"]
    if digest(path) != row["inputSha"].lower():
        raise ValueError("Expected identical R replay file")
    with zipfile.ZipFile(path) as z:
        x = np.frombuffer(z.read("audio.pcm"), "<i2").astype("f")/32768
        if len(x) != RATE*int(row["streamSeconds"]):
            raise ValueError("Invalid stream length")
        muted = None
        if name == "self":
            playback = np.frombuffer(z.read("playback.bin"), "u1")
            muted = np.convolve(playback, np.ones(26, "u1"))[:len(playback)] > 0
            x.reshape(-1, 160)[muted] = 0
        start = time.process_time()
        events, stats = detect(x, muted, model, rec, legacy, shorter)
        cpu = time.process_time()-start
        if name.startswith("human"):
            marks = set(np.flatnonzero(np.frombuffer(z.read("slots.bin"), "u1")))
            if len(marks) != int(row["expectedSlots"]):
                raise ValueError("Changed scoring labels")
        elif name == "self":
            marks = set(range(1, 100, 2))
        elif name.startswith("negative") or name in ("bed", "near", "stress"):
            marks = set()
        else:
            marks = set(range(100))
    hits = len({e//64000 for e in events}.intersection(marks))
    baseline = int(row["matchedSlots"] if name.startswith("human") else row["hitSlots"]) if marks else 0
    return dict(block=name, seconds=row["streamSeconds"], expected=len(marks), rHits=baseline,
                rFalse=int(row["verified"])-baseline, **stats, hits=hits, false=len(events)-hits,
                processMs=round(1000*cpu), inputSha=row["inputSha"])


def run(lab, groups, filename, shorter=False, blocks=None):
    folder = lab/"research-wake"
    path = folder/"temporal.npz"
    with np.load(path, allow_pickle=False) as data:
        model = [data[k] for k in data.files]
    rec = recognizer(lab)
    failed = 0
    with (folder/filename).open("x", encoding="utf8", newline="") as out:
        writer = None
        for group in groups:
            with (REPO/f"emulator/M1-stream-r-{group}.csv").open(encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    if blocks is not None and row["block"] not in blocks:
                        continue
                    result = stream(lab/"stream"/(row["block"]+".zip"), row, model, rec, filename=="dev.csv", shorter)
                    if shorter:
                        result["historyMs"] = 800
                    result.update(group=group, threshold=LIMIT, weights=digest(path))
                    if not writer:
                        writer = csv.DictWriter(out, result, lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(result)
                    out.flush()
                    print(row["block"], result["checks"], result["hits"], result["false"], flush=True)
                    failed += result["false"]
    if failed:
        sys.exit("Rejected: unexpected activation")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("split", choices=["dev", "onset", "check", "stress", "shortdev", "shortcheck"])
    args = cli.parse_args()
    root = args.lab.resolve()
    if root.is_relative_to(REPO):
        cli.error("Use the private Lab outside Git")
    if args.split == "shortdev":
        run(root, ["humandev", "all"], "shortdev.csv", True,
            {"humandev", "humandevnoise", "humandevother", "humandevothernoise", "quiet", "self"})
        sys.exit(0)
    if args.split == "shortcheck":
        run(root, ["human", "stress", "all", "loud", "loud2"], "shortcheck.csv", True)
        sys.exit(0)
    run(root, {"dev": ["humandev"], "onset": ["humandev"], "check": ["human", "stress", "all", "loud", "loud2"],
               "stress": ["stress"]}[args.split], args.split+".csv")
