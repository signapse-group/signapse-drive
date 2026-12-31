"""Validate the streaming M1 test matrix without replaying any audio."""
import argparse
import csv
from pathlib import Path
import re
from statistics import median
import sys


def load(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def validate(rows):
    seen = {}
    configs = set()
    sources = set()
    numeric = ("streamSeconds", "candidates", "verified", "hitSlots", "cpuMs", "wallMs", "pssKiB",
               "standbyKiB", "loads", "coldMs", "mutedTicks", "playbackHits")
    for entry in rows:
        name = entry["block"]
        if name in seen or entry["inputSha"].lower() in sources:
            raise ValueError("Repeated block or source")
        if not all(re.fullmatch("[0-9a-fA-F]{64}", entry[key]) for key in ("inputSha", "apk")):
            raise ValueError("Missing digest")
        sources.add(entry["inputSha"].lower())
        configs.add(tuple(entry.get(key) for key in ("apk", "model", "firmware", "sdk", "abi", "keepSeconds",
                                                    "bandCheck", "arenaDisabled", "onsetCheck")))
        if entry.get("traceSamples"):
            raise ValueError("Keep memory traces out of timing comparisons")
        row = {key: int(entry[key]) for key in numeric}
        for key in ("residentTicks", "activeMaxKiB", "maxColdMs", "extensions", "rechecks", "filtered", "extra",
                    "bandCheck", "bandRejected", "arenaDisabled", "onsetCheck", "onsetTests",
                    "onsetCandidates", "onsetConfirmed"):
            if key in entry:
                row[key] = int(entry[key])
        if ("bandCheck" in row) != ("bandRejected" in row):
            raise ValueError("Incomplete spectral counters")
        onset_fields = {"onsetCheck", "onsetTests", "onsetCandidates", "onsetConfirmed"}
        if onset_fields.intersection(row) and not onset_fields.issubset(row):
            raise ValueError("Incomplete speech onset counters")
        expected = 1800 if re.fullmatch("negative(0[0-9]|1[0-5])", name) else (
            640 if name in ("stress", "near") or name.startswith("human") else 400)
        if min(row.values()) < 0 or row["streamSeconds"] != expected or not row["wallMs"] or not row["cpuMs"]:
            raise ValueError(f"Incomplete block {name}")
        checks = row["candidates"] - row.get("filtered", 0)
        if not (row["playbackHits"] <= row["verified"] <= checks and row.get("extra", 0) <= row["candidates"]
                and row.get("bandCheck", 0) in (0, 1)
                and row.get("arenaDisabled", 0) in (0, 1)
                and row.get("onsetCheck", 0) in (0, 1)
                and row.get("onsetCheck", 0) <= row.get("bandCheck", 0)
                and row.get("onsetTests", 0) <= expected * 100 * row.get("onsetCheck", 0)
                and row.get("onsetConfirmed", 0) <= row.get("onsetCandidates", 0) <= min(
                    row["candidates"], row.get("onsetTests", 0))
                and row.get("onsetConfirmed", 0) <= min(row.get("rechecks", 0), row["verified"])
                and row.get("bandRejected", 0) <= row.get("bandCheck", 0)*row.get("filtered", 0)
                and row["hitSlots"] <= min(row["verified"], expected // 4)
                and row["loads"] <= checks and row.get("residentTicks", 0) <= 100*expected
                and row.get("rechecks", 0) <= row.get("extensions", 0) <= checks
                and row["mutedTicks"] == (16250 if name == "self" else 0)):
            raise ValueError(f"Inconsistent counters {name}")
        if name.startswith("human"):
            row["expectedSlots"] = int(entry["expectedSlots"])
            row["matchedSlots"] = int(entry["matchedSlots"])
            if (row["expectedSlots"] != (0 if "other" in name else 56)
                    or not 0 <= row["matchedSlots"] <= min(row["hitSlots"], row["expectedSlots"])):
                raise ValueError("Inconsistent human wake windows")
        seen[name] = row
    if len(configs) != 1:
        raise ValueError("Empty or mixed configuration")
    return seen


def compare_inputs(groups, retention=False, models=False):
    # ZIP contains both enrollment templates and the continuous test signal.
    # For retention tests APK and filter are fixed, only the timeout can change.
    fields = ("firmware", "sdk", "abi", "inputSha")
    if not models:
        fields += ("model",)
    else:
        fields += ("apk", "bandCheck", "arenaDisabled", "onsetCheck")
    fields += ("apk", "bandCheck", "arenaDisabled", "onsetCheck") if retention else ("keepSeconds",)
    def signature(rows):
        return {r["block"]: tuple(str(r.get(key, 0)).lower() for key in fields) for r in rows}
    first = signature(groups[0])
    if any(signature(rows) != first for rows in groups[1:]):
        raise ValueError("Different inputs or runtimes in streaming comparison")


def human_report(rows):
    data = validate(rows)
    dev = all(k.startswith("humandev") for k in data)
    if dev:
        data = {key.replace("humandev", "human", 1): r for key, r in data.items()}
    if data.keys() != {"human", "humannoise", "humanother", "humanothernoise"}:
        raise ValueError("Expected four continuous VN-SLU streams")
    false = sum(r["verified"] - r["matchedSlots"] for r in data.values())
    return dict(apk=rows[0]["apk"], model=rows[0]["model"], bandCheck=rows[0]["bandCheck"],
                split="dev" if dev else "check",
                arenaDisabled=rows[0].get("arenaDisabled", 0), keepSeconds=rows[0]["keepSeconds"],
                onsetCheck=rows[0].get("onsetCheck", 0),
                onsetTests=sum(r.get("onsetTests", 0) for r in data.values()),
                onsetCandidates=sum(r.get("onsetCandidates", 0) for r in data.values()),
                onsetConfirmed=sum(r.get("onsetConfirmed", 0) for r in data.values()),
                original=data["human"]["matchedSlots"], noise10=data["humannoise"]["matchedSlots"],
                otherOriginal=data["humanother"]["verified"], otherNoise10=data["humanothernoise"]["verified"],
                extraOnCalls=false-data["humanother"]["verified"]-data["humanothernoise"]["verified"],
                candidates=sum(r["candidates"] for r in data.values()),
                filtered=sum(r["filtered"] for r in data.values()),
                bandRejected=sum(r["bandRejected"] for r in data.values()),
                loads=sum(r["loads"] for r in data.values())), false


def report(rows, retention=False):
    data = validate(rows)
    negatives = {f"negative{i:02}" for i in range(4 if retention else 16)}
    other_negatives = set() if retention else {"near", "bed"}
    positives = {} if retention else dict(quiet=100, noisy=100, music=100, clean2=100, noise2=100, self=50)
    if set(data) != negatives | other_negatives | set(positives):
        raise ValueError("Missing or unexpected blocks. Keep the stress test separate.")
    speech = [data[k] for k in sorted(negatives)]

    def total(key):
        return sum(row[key] for row in speech)

    seconds = total("streamSeconds")
    false_wakes = sum(data[k]["verified"] for k in negatives | other_negatives)
    duplicates = sum(data[k]["verified"] - data[k]["hitSlots"] for k in positives)
    if any(data[k]["hitSlots"] > size for k, size in positives.items()):
        raise ValueError("Impossible positive count")
    summary = dict(apk=rows[0]["apk"], model=rows[0]["model"], keepSeconds=rows[0].get("keepSeconds", ""),
                   seconds=seconds, candidates=total("candidates"),
                   filtered=sum(row.get("filtered", 0) for row in speech), loads=total("loads"),
                   speechWakes=total("verified"), cpuMs=total("cpuMs"), coldMs=total("coldMs"),
                   normalizedCpuPct=round(total("cpuMs") / (seconds * 10), 3),
                   medianBlockCpuPct=round(median(row["cpuMs"] / (10*row["streamSeconds"]) for row in speech), 3),
                   peakBlockCpuPct=round(max(row["cpuMs"] / (10*row["streamSeconds"]) for row in speech), 3),
                   residentPct=round(total("residentTicks")/seconds, 2) if "residentTicks" in speech[0] else "",
                   standbyMedianKiB=median(row["standbyKiB"] for row in speech),
                   activeMaxKiB=max(row.get("activeMaxKiB", 0) for row in speech) or "",
                   releaseMedianKiB=median(row["pssKiB"] for row in speech),
                   maxColdMs=max(row.get("maxColdMs", 0) for row in speech) or "",
                   nearWakes=data["near"]["verified"] if not retention else "",
                   musicBedWakes=data["bed"]["verified"] if not retention else "",
                   playbackWakes=sum(r["playbackHits"] for r in data.values()),
                   duplicateWakes=duplicates, **{k: data[k]["hitSlots"] for k in positives})
    summary["bandCheck"] = rows[0].get("bandCheck", 0)
    summary["arenaDisabled"] = rows[0].get("arenaDisabled", 0)
    summary["onsetCheck"] = rows[0].get("onsetCheck", 0)
    for field in ("onsetTests", "onsetCandidates", "onsetConfirmed"):
        summary[field] = sum(row.get(field, 0) for row in speech)
    summary["bandRejected"] = sum(row.get("bandRejected", 0) for row in speech)
    return summary, false_wakes + summary["playbackWakes"] + duplicates


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("paths", type=Path, nargs="+")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--retention", action="store_true")
    mode.add_argument("--human", action="store_true")
    cli.add_argument("--compare-models", action="store_true")
    cli.add_argument("--require-zero", action="store_true")
    args = cli.parse_args()
    if args.compare_models and not args.human:
        cli.error("Use --compare-models for the paired human trials only")
    tests = [load(p) for p in args.paths]
    results = [human_report(r) if args.human else report(r, args.retention) for r in tests]
    compare_inputs(tests, args.retention, args.compare_models)
    writer = csv.DictWriter(sys.stdout, results[0][0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(result for result, errors in results)
    if args.require_zero and any(errors for result, errors in results):
        sys.exit("Unexpected wake, duplicate or playback detection")
