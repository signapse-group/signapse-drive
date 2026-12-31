"""Evaluate self-recorded SmartRoomSimulator speech. Only aggregate results leave the lab."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
from pathlib import Path
import re
import sys
import zipfile

from pipeline_report import from_folder, parse


# Labels in thanhtvt/SmartRoomSimulator at 69f8660744e7d0f5d6b5204fa445c03f53b52157.
# Other media requests, e.g. changing tracks, are not negative examples.
LABELS = {10: "dừng nhạc", 4: "tắt đèn", 5: "tắt đèn đi", 17: "tắt tv"}
ARCHIVE_SHA = "8416edc37c667578625ab1439512959c184054760d50299079a26e6081e61801"
COUNTS = {"pause": 179, "rivals": 533}


def unique(records):
    # Drop every occurrence if different command classes contain identical PCM.
    by_hash = defaultdict(set)
    for key, label in records:
        by_hash[key].add(label)
    return {key: next(iter(labels)) for key, labels in by_hash.items()
            if len(labels) == 1 and next(iter(labels)) in LABELS}


def prepare(root, music=None):
    import numpy as np
    import soundfile as sf
    from pipeline_samples import encode, instrumental, noise
    folder = root / "room"
    archive = folder / "speech.zip"
    with archive.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    print("Source SHA-256", digest)
    if digest != ARCHIVE_SHA:
        raise ValueError("Unexpected archive revision")
    if music:
        with music.open("rb") as f:
            print("Background SHA-256", hashlib.file_digest(f, "sha256").hexdigest())
        track = instrumental(music)
    earlier = set()
    previous = root / "real-stop/pause.zip"
    if previous.is_file():
        with zipfile.ZipFile(previous) as z:
            earlier.add(hashlib.sha256(z.read("0.wav")[44:]).digest())
    records = []
    audio = {}
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            if not entry.filename.lower().endswith(".wav"):
                continue
            label = int(Path(entry.filename).parent.name)
            if not 44 <= entry.file_size <= 1048576:
                raise ValueError("Unexpected WAV size")
            samples, rate = sf.read(io.BytesIO(z.read(entry)), dtype="int16")
            if rate != 16000 or samples.ndim != 1:
                raise ValueError("Expected 16 kHz mono")
            if not 320 <= len(samples) <= 192000 or not samples.any():
                continue
            key = hashlib.sha256(samples.astype("<i2").tobytes()).digest()
            if key in earlier:
                continue
            records.append((key, label))
            if label in LABELS:
                audio[key] = samples
    items = sorted(unique(records).items())
    rng = np.random.default_rng(330919 if music else 330918)
    for name, positive in (("pause", True), ("rivals", False)):
        selected = [(key, label) for key, label in items if (label == 10) == positive]
        print(name, len(selected), "unique recordings")
        if len(selected) != COUNTS[name]:
            raise ValueError("Check the class split")
        for start in range(0, len(selected), 96):
            index = 1 + start//96
            paths = ([folder/f"{name}{index}-{level}db.zip" for level in (10, 0)] if music else
                     [folder/f"{name}{index}.zip", folder/f"{name}noise{index}.zip"])
            if any(path.exists() for path in paths):
                raise FileExistsError("Use a new lab for another dataset")
            with zipfile.ZipFile(paths[0], "x") as a, zipfile.ZipFile(paths[1], "x") as b:
                for i, (key, label) in enumerate(selected[start:start+96]):
                    x = audio[key]
                    if music:
                        offset = int(rng.integers(0, len(track)-len(x)+1))
                        bed = track[offset:offset+len(x)]
                        if not bed.any():
                            raise ValueError("Empty background")
                        bed = bed * (np.linalg.norm(x.astype(float)) / np.linalg.norm(bed))
                        mixes = (x + bed / np.sqrt(10), x + bed)
                        samples_pair = [y / max(1., np.max(np.abs(y))/32767) for y in mixes]
                    else:
                        samples_pair = (x, noise(x.astype(float), rng))
                    for dest, samples in zip((a, b), samples_pair):
                        dest.writestr(f"{i}.wav", encode(samples))
                        dest.writestr(f"{i}.ref", LABELS[label])
            print(name, index, min(96, len(selected)-start), "paired clips")


def metrics(cases, positive):
    if not 1 <= len(cases) <= 96 or any(row["positive"] != positive for row in cases):
        raise ValueError("Invalid room annotations")
    if positive and any(int(r["words"]) != 2 for r in cases):
        raise ValueError("Expected two-word pause requests")
    return dict(cases=len(cases), durationMs=sum(int(r["durationMs"]) for r in cases),
                noSpeech=sum(int(r["segments"]) == 0 for r in cases),
                split=sum(int(r["segments"]) > 1 for r in cases),
                decoded=sum(int(r["asrUs"]) > 0 for r in cases),
                retries=sum(r.get("pauseRetry") == "true" for r in cases),
                rescued=sum(r.get("pauseConfirmed") == "true" and int(r["errors"]) == 0 for r in cases),
                exact=sum(int(r["errors"]) == 0 for r in cases),
                exactConfirm=sum(int(r["errors"]) == 0 and r["outcome"] == "CONFIRM" for r in cases),
                asks=sum(r["outcome"] == "CONFIRM" for r in cases),
                rejects=sum(r["outcome"] == "REJECT" for r in cases),
                expired=sum(r["outcome"] == "EXPIRED" for r in cases),
                actions=sum(r["outcome"] == "ACCEPT" for r in cases))


def condition(name):
    match = re.fullmatch(r"room-(pause|rivals)(noise)?([1-6])(?:-(10|0)db)?", name)
    if not match:
        raise ValueError("Unexpected room batch")
    group, noise, index, music = match.groups()
    size = min(96, COUNTS[group] - (int(index) - 1) * 96)
    if size <= 0 or (noise and music):
        raise ValueError("Invalid room batch or mixed condition")
    variant = "music"+music if music else "noise10" if noise else "original"
    return group, variant, size


def report(folder):
    for meta in from_folder(folder):
        name = meta["batch"].split("-vi-")[0]
        group, variant, size = condition(name)
        cases = parse(folder / (meta["batch"] + ".txt"))[-1]
        if meta["route"] != "FILE" or len(cases) != size:
            raise ValueError("Use only complete room batches")
        yield dict(batch=meta["batch"], model=meta["model"], profile=meta["profile"],
                   group=group, condition=variant, **metrics(cases, group == "pause"),
                   inputSha=meta["inputSha"], apk=meta["apk"], reportSha=meta["reportSha"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode", choices=("prepare", "report"))
    cli.add_argument("folder", type=Path)
    cli.add_argument("--music", type=Path, help="Prepare separate 10/0 dB pairs from an original instrumental")
    args = cli.parse_args()
    if args.mode == "prepare":
        lab = args.folder.resolve()
        if lab.is_relative_to(Path(__file__).resolve().parents[1]):
            cli.error("Keep all source recordings outside the checkout")
        prepare(lab, args.music)
    else:
        if args.music:
            cli.error("--music is only for prepare")
        results = list(report(args.folder))
        writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
        if any(row["actions"] for row in results):
            sys.exit("Unexpected action. Even a matching pause action bypasses required confirmation.")
