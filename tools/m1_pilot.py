"""Compare only matched Android batches. No partial result constitutes M1.5."""
import argparse
import csv
from math import ceil
from pathlib import Path
from statistics import median
import sys

from regression import batches, decision, score, MATCH

ROOT = Path(__file__).resolve().parents[1] / "emulator"
V3 = "31a2470836e4fe3b510fe745dac8380e7c19da3c62ddc1ff66973e9ff7f41887"
V4C = "8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34"


def read(folder):
    return {k: (meta, rows) for k, meta, rows in batches([folder])}


def p95(values):
    return sorted(values)[ceil(.95 * len(values))-1] if values else ""


def compare(lab, folder, v4c=False, ort=False):
    with (ROOT/"M1-reference-r.csv").open(encoding="utf-8-sig") as f:
        ref = {r["fixture"]: r for r in csv.DictReader(f)}
    variant = read(folder)
    if not variant:
        raise ValueError("No reports")
    profile = next(iter(variant.values()))[0]["profile"]
    anchor = read(lab/"research-r4"/f"results-{V3}-{profile}")
    previous = read(lab/"research-joint/v4cdual"/f"results-{V4C}-{profile}") if v4c else None
    original = read(lab/("m15-r-prefix" if profile == "PREFIX" else "m15-r-matrix"))
    for key, (info, rows) in variant.items():
        before, base = original[key]
        control, old = anchor[key]
        if (before["model"] != "vi-r4-opt" or control["model"] != "vi-r4-opt" or
                info["model"] != ("vi-r4-ort" if ort else "vi-r4-opt") or
                any(before[k] != info[k] or control[k] != info[k] for k in MATCH + ("profile","threads","acoustic"))
                or ref[key]["reportSha"].lower() != before["reportSha"].lower()
                or "".join(map(decision, base)) != ref[key]["outcomes"]):
            raise ValueError(f"Not comparable: {key}")
        v3 = dict(ref[key], outcomes="".join(map(decision, old)))
        extra = {}
        if previous:
            prior, prior_cases = previous[key]
            if (prior["apk"].lower() != "c998f38597dab1985f803e5418807c3fc57b2447a093698ec174fe6251f480c3"
                    or prior["model"] != "vi-r4-opt"
                    or any(prior[k] != info[k] for k in MATCH + ("profile","threads","acoustic"))):
                raise ValueError(f"V4c inputs differ: {key}")
            frozen = dict(ref[key], outcomes="".join(map(decision, prior_cases)))
            for t in score(frozen, info, rows):
                extra[t["group"]] = dict(v4c=t["before"], gainedVsV4c=t["gained"], lostVsV4c=t["lost"],
                    v4cExtra=t["extraBefore"], v4cNegative=t["negativePromptsBefore"], vsV4c=t["status"])
        for r, s in zip(score(ref[key], info, rows), score(v3, info, rows), strict=True):
            yield dict(apk=info["apk"], **({"model":info["model"]} if ort else {}), **r, v3=s["before"], gainedVsV3=s["gained"], lostVsV3=s["lost"],
                       v3Extra=s["extraBefore"], v3Negative=s["negativePromptsBefore"], vsV3=s["status"],
                       **extra.get(r["group"], {}))
    for name, data in (("R", original), ("V3", anchor), ("V4c", previous), ("study", variant)):
        if data is None:
            continue
        meta, cases = zip(*(data[key] for key in variant))
        warm = [int(r["totalUs"])/1000 for batch in cases for r in batch[1:] if int(r["asrUs"])]
        cold = [int(m["loadMs"])+int(m["firstUs"])/1000 for m in meta]
        print(name, profile, len(meta), "loads p50 ms", median(int(m["loadMs"]) for m in meta),
              "cold p95 ms", p95(cold), "warm", len(warm), "p95 ms", p95(warm),
              "max PSS KiB", max(int(m["maxSamplePssKiB"]) for m in meta),
              "released max KiB", max(int(m["releasedPssKiB"]) for m in meta),
              "CPU ms", sum(int(m["cpuTotalMs"]) for m in meta), file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--v4c", action="store_true")
    parser.add_argument("--ort", action="store_true", help="Explicit cross-format comparison to the ONNX controls")
    args = parser.parse_args()
    result = list(compare(args.lab, args.folder, args.v4c, args.ort))
    writer = csv.DictWriter(sys.stdout, result[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)
    if any(row["status"] == "BLOCK" for row in result):
        sys.exit("Unsafe candidate")
