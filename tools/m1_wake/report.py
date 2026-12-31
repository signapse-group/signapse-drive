"""Bind aggregate PC outcomes to exact R inputs. Reject partial/unsafe candidate sets."""
import argparse
import csv
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
GROUPS = {"dev": ["humandev"], "onset": ["humandev"],
          "check": ["human", "stress", "all", "loud", "loud2"]}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def verify(records, split):
    reference = {}
    for group in GROUPS[split]:
        for row in read(REPO/f"emulator/M1-stream-r-{group}.csv"):
            key = group, row["block"]
            if key in reference:
                raise ValueError("Duplicated baseline")
            reference[key] = row
    if len(records) != len(reference) or not records:
        raise ValueError(f"Incomplete {split} comparison")
    if len({(r["threshold"], r["weights"]) for r in records}) != 1:
        raise ValueError("Mixed candidate settings")
    for row in records:
        ref = reference.pop((row["group"], row["block"]))
        if row["inputSha"] != ref["inputSha"] or row["seconds"] != ref["streamSeconds"]:
            raise ValueError("Different inputs")
        expected = int(ref.get("expectedSlots", 50 if row["block"] == "self" else
            0 if row["block"].startswith("negative") or row["block"] in ("near", "stress", "bed") else 100))
        baseline = int(ref.get("matchedSlots", ref["hitSlots"])) if expected else 0
        if (int(row["expected"]) != expected or int(row["rHits"]) != baseline or
                int(row["rFalse"]) != int(ref["verified"])-baseline):
            raise ValueError("Different ground truth")
        if not (0 <= int(row["hits"]) <= expected and int(row["false"]) >= 0 and
                int(row["hits"])+int(row["false"]) <= int(row["rechecks"]) <=
                int(row["checks"]) <= int(row["proposals"])):
            raise ValueError("Inconsistent detection counts")


def union_bounds(row):
    # Distinct scored windows only. Cannot establish an operational false-wake
    # rate for a fused system without timestamps, refractory rules and replay.
    n, a, b = (int(row[k]) for k in ("expected", "rHits", "hits"))
    if not 0 <= min(a, b) <= max(a, b) <= n:
        raise ValueError("Invalid detection counts")
    if not n or int(row["rFalse"]) or int(row["false"]):
        return None
    return dict(block=row["block"], expected=n, rHits=a, pcHits=b,
                minUnion=max(a, b), maxUnion=min(n, a+b),
                minOverlap=max(0, a+b-n), maxOverlap=min(a, b),
                inputSha=row["inputSha"])


def summarize(directory):
    settings = set()
    rejected = False
    for split in GROUPS:
        records = read(directory/f"{split}.csv")
        verify(records, split)
        settings.add((records[0]["weights"], records[0]["threshold"]))
        for group in GROUPS[split]:
            subset = [r for r in records if r["group"] == group]
            for negative in (False, True):
                rows = [r for r in subset if (int(r["expected"]) == 0) == negative]
                if not rows:
                    continue
                values = {k: sum(int(r[k]) for r in rows) for k in
                          ("seconds", "expected", "rHits", "hits", "rFalse", "false", "checks", "processMs")}
                print(split, group, "negative" if negative else "positive", values)
                if split != "dev" and values["false"]:
                    rejected = True
    if len(settings) != 1:
        raise ValueError("Changed model during replay")
    return rejected


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--bounds", type=Path)
    args = parser.parse_args()
    failed = summarize(args.directory)
    if args.bounds:
        bounds = [b for row in read(args.directory/"check.csv") if (b := union_bounds(row))]
        if not bounds:
            sys.exit("No eligible streams")
        with args.bounds.open("x", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, bounds[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(bounds)
    if failed:
        sys.exit("Reject candidate with unexpected triggers")
