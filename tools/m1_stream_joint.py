"""Check paired inputs, duplicates, TTS and false wakes before publishing stream counts."""
import csv
import hashlib
from pathlib import Path
import sys
from statistics import median

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def collect(folder, lab, trace=False):
    baseline = {row["block"]: row for path in (ROOT/"emulator").glob("M1-stream-r-*.csv")
                if path.stem.split("-")[-1] in {"all", "stress", "human", "humandev", "loud", "loud2"}
                for row in read(path)}
    apk = folder/"snapshot/app/build/outputs/apk/emulator/app-emulator.apk"
    pin = hashlib.sha256(apk.read_bytes()).hexdigest().upper()
    for key, old in baseline.items():
        path = (folder/"trace" if trace else folder)/(key+".csv")
        if not path.exists():
            continue
        row, = read(path)
        if bool(row.get("traceSamples")) != trace:
            raise ValueError("Keep diagnostic and timing runs separate")
        if trace and (int(row["traceSamples"]) < 1 or int(row["traceActiveKiB"]) < 1):
            raise ValueError("No active memory trace")
        if (row["block"] != key or row["apk"] != pin or
                any(row[k] != old[k] for k in ("model","abi","sdk","firmware","inputSha","streamSeconds",
                                                "keepSeconds","onsetCheck","bandCheck","arenaDisabled","mutedTicks"))):
            raise ValueError(f"Different replay: {key}")
        with (lab/"stream"/(key+".zip")).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != row["inputSha"].lower():
                raise ValueError("Changed stream")
        expected = 0 if key in ("near","stress","bed") or "other" in key or key.startswith("negative") else (
            56 if key.startswith("human") else 50 if key == "self" else 100)
        if key.startswith("human") and int(row["expectedSlots"]) != expected:
            raise ValueError("Changed windows")
        def hits(r):
            if not expected:
                return 0
            return int(r.get("matchedSlots", r["hitSlots"])) - int(r["playbackHits"])
        actual = hits(row)
        if not 0 <= actual <= expected or actual > int(row["verified"]):
            raise ValueError(key)
        extra={}
        if "mapped" in row:
            # Keep the original request identifier for row validation.
            encoder="weights/wake.ort" if int(row["mapped"]) else None
            source=folder/"snapshot"/encoder if encoder else lab/"extended.onnx"
            if int(row.get("externalWeights",0)):
                source=folder/"snapshot/weights/wake.onnx"
                with source.with_suffix(".bin").open("rb") as f:
                    extra["dataSha"]=hashlib.file_digest(f,"sha256").hexdigest()
                if extra["dataSha"]!="66ae3068c8d074e4b7fbea1c4fc0f6ad3498ec136d7a8773688afaf91a4cff29":
                    raise ValueError("Changed external data")
            if "binds" in row and (row["binds"]!=row["loads"] or int(row["reclaims"]) < int(row["loads"])):
                raise ValueError("Missing memory window")
            with source.open("rb") as f:
                extra["encoderSha"]=hashlib.file_digest(f,"sha256").hexdigest()
            extra["peakKiB"]=max(int(row.get(k,0)) for k in ("standbyKiB","activeMaxKiB","pssKiB","loadedPss","traceSetupKiB","traceActiveKiB"))
            extra["over180"]=int(extra["peakKiB"]>180*1024)
        yield dict(expected=expected, rHits=hits(old), hits=actual, false=int(row["verified"])-actual,
                   rLoads=old["loads"], cpuPct="" if trace else round(int(row["cpuMs"])/int(row["streamSeconds"])/10, 3), **extra, **row)


if __name__ == "__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--trace",action="store_true")
    args=cli.parse_args()
    rows = list(collect(args.folder, args.lab, args.trace))
    if not rows:
        cli.error("No completed blocks")
    keys = list(dict.fromkeys(k for r in rows for k in r))
    writer = csv.DictWriter(sys.stdout, keys, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    neg = [r for r in rows if r["block"].startswith("negative")]
    if neg and not args.trace:
        print("FLEURS", sum(int(r["streamSeconds"]) for r in neg), "s",
              "median CPU %", median(r["cpuPct"] for r in neg),
              "loads", sum(int(r["loads"]) for r in neg), file=sys.stderr)
    if any(r["false"] for r in rows):
        sys.exit("False wake")
