"""Disjoint first observed failure per immediate command. No text or case IDs."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tools"))
from regression import GROUPS, IMMEDIATE, batches, condition, score

KEYS = "correct unsafe noWake noSegment split wordError disagreement acousticVeto veto confirm other".split()


def bucket(row):
    if row["correct"]:
        return "correct"
    if row["unsafe"]:
        return "unsafe"
    if row["keyword"] and not row["wakeVerified"]:
        return "noWake"
    if int(row["segments"]) == 0:
        return "noSegment"
    if int(row["segments"]) > 1:
        return "split"
    if int(row["errors"]):
        return "wordError"
    if row["disagree"] == "true":
        return "disagreement"
    if row["acousticVeto"] == "true":
        return "acousticVeto"
    if row["veto"] == "true":
        return "veto"
    if row["outcome"] == "CONFIRM":
        return "confirm"
    return "other"


def counts(background, prefix):
    with (ROOT/"emulator/M1-reference-r.csv").open(encoding="utf-8-sig") as f:
        refs = {r["fixture"]:r for r in csv.DictReader(f)}
    apks = set()
    for folder, route in ((background, "BACKGROUND"), (prefix, "PREFIX")):
        for name, info, cases in batches([folder]):
            ref = refs.pop(name)
            list(score(ref, info, cases))
            apks.add(info["apk"])
            if info["profile"] != route or len(apks) != 1:
                raise ValueError("Unexpected profile or mixed APK")
            for group in sorted(set(ref["groups"]) & IMMEDIATE):
                c = Counter(bucket(r) for label, r in zip(ref["groups"], cases, strict=True) if label == group)
                yield dict(fixture=name, condition=condition(name), group=GROUPS[group], total=sum(c.values()),
                           **{k: c[k] for k in KEYS}, apk=info["apk"])
    if refs:
        raise ValueError("Incomplete evaluation")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("background", type=Path)
    cli.add_argument("prefix", type=Path)
    args = cli.parse_args()
    rows = list(counts(args.background, args.prefix))
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
