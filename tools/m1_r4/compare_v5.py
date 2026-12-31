"""Check source parity and print per-condition V4c vs V5 counts. No transcript data."""
from pathlib import Path
import csv
import sys

ROOT = Path(__file__).resolve().parent
KEYS = ("cases", "words", "trialErrors", "after", "trialMusicError", "correctSupportedAfter", "otherSupportedAfter")
PINS = {
    "v4c": "8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34",
    "v5": "3bb3392f076a1f4a0b24339d84bf999d672d68cd1acbaa2cefd93e1bdbc950f2",
}


def load(name, part):
    data = {}
    with (ROOT/f"{part}-{name}.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            key = row["batch"], row["group"]
            if row["candidateSha"] != PINS[name] or key in data:
                raise ValueError(f"Mixed or repeated {part} batch")
            data[key] = dict((k, int(row[k])) for k in KEYS)
    return data


def compare(part):
    ref, v5 = (load(name, part) for name in PINS)
    if ref.keys() != v5.keys() or len(v5) != (13 if part=="dev" else 31):
        raise ValueError("Incomplete batch keys")
    grouped = {}
    for key in ref:
        if any(ref[key][k] != v5[key][k] for k in ("cases", "words")):
            raise ValueError("Mismatched inputs")
        batch, group = key
        if part == "dev":
            condition = "vkyc-dev" if batch == "vkyc/dev" else "piper"
        else:
            condition = "noise10" if batch.startswith("vkyc/noise") else "original"
        grouped.setdefault((condition, group), []).append(key)
    for (condition, group), items in sorted(grouped.items()):
        for name, values in zip(PINS, (ref, v5)):
            yield dict(split=part, condition=condition, group=group, model=name,
                       **{k:sum(values[i][k] for i in items) for k in KEYS})


if __name__ == "__main__":
    data = [row for split in ("dev", "held") for row in compare(split)]
    writer = csv.DictWriter(sys.stdout, list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    if any(row["otherSupportedAfter"] for row in data):
        raise SystemExit("Unexpected acoustic support")
