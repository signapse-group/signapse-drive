"""Same-input aggregate comparison. No per-case gain/loss without paired output."""
import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
FIELDS = ("after", "trialErrors", "trialMusicError", "correctSupportedAfter", "otherSupportedAfter")
BASE = ("before", "baseErrors", "baseMusicError", "correctSupportedBefore", "otherSupportedBefore")


def load(*files):
    rows = {}
    for file in files:
        with (ROOT/file).open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                key = row["batch"], row["group"]
                if key in rows:
                    raise ValueError("Duplicate result")
                rows[key] = row
    return rows


def summary(held=False):
    v3 = load("off-v3.csv", "held-v3.csv") if held else load("dev-v3.csv")
    variants = {"R": (v3, BASE), "V3": (v3, FIELDS)}
    if not held:
        variants["V4b"] = (load("dev-v4b.csv"), FIELDS)
    variants["V4c"] = (load("held-v4c.csv" if held else "dev-v4c.csv"), FIELDS)
    for name, (rows, fields) in variants.items():
        if rows.keys() != v3.keys() or len({r["candidateSha"] for r in rows.values()}) != 1:
            raise ValueError("Incomplete or mixed run")
        for key, row in sorted(rows.items()):
            if any(v3[key][k] != row[k] for k in ("cases", "words")):
                raise ValueError("Changed reference")
            yield dict(batch=key[0], group=key[1], model=name, cases=row["cases"], words=row["words"],
                       **dict(zip(("exact","errors","musicError","exactSupported","otherSupported"),
                                  (row[f] for f in fields), strict=True)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--held", action="store_true")
    records = list(summary(cli.parse_args().held))
    writer = csv.DictWriter(sys.stdout, records[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
