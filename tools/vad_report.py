"""Compare VAD boundaries with the clean waveform, without using its transcript."""
import argparse
import csv
import hashlib
import io
from math import ceil
from pathlib import Path
import sys
import wave
import zipfile

import numpy as np

from pipeline_report import parse


def energy_bounds(samples, robust=False):
    # 10 ms frame RMS within 34 dB of the peak and above -50 dBFS. These
    # are independent waveform markers, never speech annotations.
    frames = np.pad(samples.astype(float), (0, -len(samples) % 160)).reshape(-1, 160)
    rms = np.sqrt(np.mean(frames * frames, axis=1))
    threshold = max(np.max(rms) * 10**(-34/20), 32768 * 10**(-50/20))
    if robust:
        # Sensitivity check for noisy originals. Ignore isolated impulses and
        # require energy at least three times the estimated recording floor.
        threshold = max(threshold, 3*np.percentile(rms, 10))
    mask = rms >= threshold
    if robust:
        mask &= np.convolve(np.pad(mask.astype(int), 2), np.ones(5), mode="valid") >= 3
    active = np.flatnonzero(mask)
    if not len(active):
        if robust:
            return None
        raise ValueError("No reference energy")
    return int(active[0])*160, min(len(samples), (int(active[-1])+1)*160)


def read(archive, idx):
    with wave.open(io.BytesIO(archive.read(f"{idx}.wav"))) as wav:
        if wav.getnchannels() != 1 or wav.getframerate() != 16000 or wav.getsampwidth() != 2:
            raise ValueError("Unexpected reference format")
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")


def score(folder, meta, batch, reference):
    report = folder / (meta["batch"] + ".txt")
    if hashlib.sha256(report.read_bytes()).hexdigest() != meta["reportSha"].lower():
        raise ValueError("Unexpected report")
    if hashlib.sha256(batch.read_bytes()).hexdigest() != meta["inputSha"].lower():
        raise ValueError("Unexpected input")
    head, config, loaded, cases = parse(report)
    if loaded["route"] != "FILE":
        raise ValueError("File route only")
    late, early, delays, sustained = [], [], [], []
    skipped = 0
    missed = split = 0
    with zipfile.ZipFile(reference) as clean:
        if len(clean.namelist()) != len(cases)*2:
            raise ValueError("Unpaired references")
        for i, row in enumerate(cases):
            data = read(clean, i)
            if int(row["durationMs"]) != len(data)//16:
                raise ValueError("Reference and test lengths differ")
            if int(row["segments"]) == 0:
                missed += 1
                continue
            if int(row["segments"]) != 1:
                split += 1
                continue
            start, end = energy_bounds(data)
            late.append(max(0, int(row["speechStart"]) - start)/16)
            early.append(max(0, end - int(row["speechEnd"]))/16)
            delays.append((int(row["firstReady"]) - end)/16)
            # Never turn a late end marker into a claim that speech was clipped.
            # Only trailing silence may be skipped, only for the first decode.
            skipped += len(data) - int(row.get("skippedSamples", 0)) < end
            bounds = energy_bounds(data, robust=True)
            if bounds is not None:
                sustained.append((int(row["firstReady"]) - bounds[1])/16)

    def q(values, level):
        return sorted(values)[ceil(level*len(values))-1] if values else ""

    return dict(batch=meta["batch"], model=head["model"], profile=config["profile"],
                cases=len(cases), missed=missed, split=split, single=len(delays),
                startsLate=sum(t > 0 for t in late), endsEarly=sum(t > 0 for t in early),
                startGapP95Ms=q(late, .95), endGapP95Ms=q(early, .95),
                readyP50Ms=q(delays, .50), readyP95Ms=q(delays, .95),
                readyBeforeEnergyEnd=sum(t < 0 for t in delays), firstPassShorterThanEnergy=skipped,
                sustainedCount=len(sustained), sustainedReadyP50Ms=q(sustained, .5),
                sustainedReadyP95Ms=q(sustained, .95),
                sustainedReadyEarly=sum(t < 0 for t in sustained),
                referenceSha=hashlib.sha256(reference.read_bytes()).hexdigest())


def rows(root, folder):
    pairs = {"scenario": "scenario", "noise": "scenario", "validation": "validation",
             "pairs": "pairs", "pairs-noise": "pairs",
             "field-pilot": "field-pilot", "field-pilotnoise": "field-pilot",
             "negative": "negative", "negative-noise": "negative",
             "challenge": "challenge", "challenge-noise": "challenge"}
    for voice in ("north", "central", "south"):
        key = "field-pilot" + voice
        pairs[key] = pairs[key+"noise"] = key
    for condition in ("ref", "10", "0"):
        pairs["vkyc-music"+condition] = "vkyc-musicref"
    for i in range(1, 5):
        for suffix in ("", "-10db", "-0db"):
            pairs[f"vkyc-track{i}{suffix}"] = f"vkyc-track{i}"
    for i in range(1, 5):
        pairs[f"vkyc-outsidenoise{i}"] = pairs[f"vkyc-outside{i}"] = f"vkyc-outside{i}"
    for i in range(1, 4):
        for name in ("unseen", "noise"):
            pairs[f"vkyc-{name}{i}"] = f"vkyc-unseen{i}"
        for name in ("second", "secondnoise"):
            pairs[f"vkyc-{name}{i}"] = f"vkyc-second{i}"

    def source(key):
        if key.startswith("vkyc-"):
            return root / "vkyc" / (key[5:] + ".zip")
        if key.startswith("field-"):
            return root / "field" / (key[6:] + ".zip")
        return root / key / "eval.zip"

    with (folder / "manifest.csv").open(encoding="utf-8-sig", newline="") as f:
        for meta in csv.DictReader(f):
            name = meta["batch"].split("-vi-", 1)[0]
            if name in pairs:
                yield score(folder, meta, source(name), source(pairs[name]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("folder", type=Path, nargs="+")
    args = cli.parse_args()
    scores = [r for p in args.folder for r in rows(args.lab, p)]
    if not scores:
        sys.exit("No comparable cases in manifests")
    writer = csv.DictWriter(sys.stdout, scores[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(scores)
