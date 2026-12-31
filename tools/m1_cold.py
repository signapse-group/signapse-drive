"""Compare paired cold Android starts on the same Lab APK and immutable inputs."""
import argparse
import csv
import hashlib
import shutil
from math import ceil
from pathlib import Path
from statistics import median
import sys

from paired_report import changes
from pipeline_report import from_folder, parse
from regression import annotations, score

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("vi-r4-opt", "vi-r4-ort")


def cold(row):
    return int(row["loadMs"]) + int(row["firstUs"])/1000


def compare(folder):
    with (ROOT/"emulator/M1-reference-r.csv").open(encoding="utf-8-sig") as src:
        refs = {r["fixture"]: r for r in csv.DictReader(src)}
    pairs = {}
    for meta in from_folder(folder):
        fixture, tail = meta["batch"].split("-vi-", 1)
        run = int(tail.rsplit("-", 1)[-1])
        if (meta["model"] not in MODELS or meta["profile"] != "BACKGROUND" or meta["traceSamples"]
                or int(meta["threads"]) != 1 or int(meta["arenaDisabled"]) != 1 or not meta["hostWindowMs"]):
            raise ValueError("Expected timed, single-thread R4 BACKGROUND runs")
        pair = pairs.setdefault((fixture, run), {})
        if meta["model"] in pair:
            raise ValueError("Duplicate trial")
        pair[meta["model"]] = meta
    for (fixture, run), pair in pairs.items():
        if set(pair) != set(MODELS):
            raise ValueError(f"Missing partner for {fixture}, trial {run}")
        a, b = [pair[k] for k in MODELS]
        if any(a[k] != b[k] for k in ("apk", "firmware", "abi", "sdk", "inputSha", "acoustic", "count")):
            raise ValueError("Unpaired trials")
        cases = [parse(folder/(m["batch"]+".txt"))[-1] for m in (a, b)]
        metrics = []
        for m, batch in zip((a,b), cases):
            groups = list(score(refs[fixture], dict(m, annotations=annotations(batch)), batch))
            metrics.append(dict(blocks=sum(r["status"]=="BLOCK" for r in groups),
                                extra=sum(r["extraAfter"] for r in groups),
                                negative=sum(r["negativePrompts"] for r in groups),
                                coldMs=round(cold(m), 3), expired=m["expired"], **{k:m[k] for k in (
                                    "correct","loadMs","asrLoadMs","verifyMs","asrLoadCpuMs","verifyCpuMs",
                                    "maxSamplePssKiB","releasedPssKiB","hostBusyPct","hostPhysicalKiB","reportSha")}))
        yield dict(fixture=fixture, trial=run, first=next(iter(pair)), count=a["count"],
                   coldSavedMs=round(cold(a)-cold(b), 3),
                   changedErrorCounts=sum(x["errors"] != y["errors"] for x,y in zip(*cases,strict=True)),
                   **changes(*cases), **{p+"_"+k:v for p,m in zip(("onnx","ort"),metrics) for k,v in m.items()},
                   inputSha=a["inputSha"], apk=a["apk"])


def summary(rows):
    for prefix in ("onnx","ort"):
        def values(key):
            return [float(r[prefix+"_"+key]) for r in rows]
        times = sorted(values("coldMs"))
        print(prefix, "pairs",len(times), "cold ms p50", median(times), "p95", times[ceil(.95*len(times))-1],
              "ready p50",median(values("loadMs")), "asr p50",median(values("asrLoadMs")),
              "over 3s",sum(t>3000 for t in times),file=sys.stderr)
    print("faster",sum(r["coldSavedMs"] > 0 for r in rows),"median paired ms saved",
          median(r["coldSavedMs"] for r in rows),file=sys.stderr)


def extract(folder, destination, model):
    """Reuse trial 1 for M1.5 without pooling retries or altering the source."""
    for p in (folder,destination):
        if p.resolve().is_relative_to(ROOT):
            raise ValueError("Keep per-case reports outside the checkout")
    if destination.exists():
        raise FileExistsError(destination)
    with (folder/"manifest.csv").open(encoding="utf-8-sig") as stream:
        records = [r for r in csv.DictReader(stream)
                   if f"-{model}-" in r["batch"] and r["batch"].endswith("-01")]
    if not records:
        raise ValueError("Missing first trial")
    destination.mkdir()
    for r in records:
        name = r["batch"]+".txt"
        if Path(name).name != name:
            raise ValueError("Unexpected batch name")
        path = destination/name
        shutil.copyfile(folder/name, path)
        if hashlib.sha256(path.read_bytes()).hexdigest().lower() != r["reportSha"].lower():
            raise ValueError("Changed source")
    with (destination/"manifest.csv").open("x", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out,records[0].keys())
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--extract", type=Path)
    cli.add_argument("--model", choices=MODELS, default=MODELS[0])
    args = cli.parse_args()
    records = list(compare(args.folder))
    writer = csv.DictWriter(sys.stdout, records[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    summary(records)
    if any(r["ort_blocks"] or r["onnx_blocks"] or int(r["ort_expired"]) or int(r["onnx_expired"]) for r in records):
        sys.exit("Unsafe or expired decision")
    if args.extract:
        extract(args.folder, args.extract, args.model)
