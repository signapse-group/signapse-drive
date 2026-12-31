"""Score paired M1 Lab runs. No audio, recognized text, destinations or speaker IDs."""
import argparse
from collections import defaultdict
import csv
import hashlib
from math import ceil
from pathlib import Path
from statistics import median
import sys


def parse(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    def fields(line):
        parts = line.split()
        row = dict(pair.split("=", 1) for pair in parts)
        if not row or len(row) != len(parts):
            raise ValueError("Empty line or duplicate metric")
        return row
    head, config, loaded, *cases = map(fields, lines)
    if head.get("arenaDisabled", "0") not in ("0", "1"):
        raise ValueError("Bad CPU arena setting")
    if "traceSamples" in head and any(int(head.get(key, 0)) < 1 for key in
            ("traceSamples", "traceSetupKiB", "traceActiveKiB", "traceNativeKiB", "traceGapMs")):
        raise ValueError("Incomplete memory trace")
    if cases and set(cases[-1]) == {"releasedPssKiB"}:
        loaded.update(cases.pop())
    if loaded["route"] not in {"WAKE", "FILE"} or not cases:
        raise ValueError("No integrated results")
    for i, row in enumerate(cases):
        if int(row["caseId"]) != i:
            raise ValueError("Duplicate or missing case")
        for key in ("correct", "unsafe", "labelOk", "positive", "parameter", "keyword", "wakeVerified"):
            if row[key] not in ("true", "false"):
                raise ValueError(f"Bad flag {key}")
            row[key] = row[key] == "true"
        if row["outcome"] not in ("ACCEPT", "REJECT", "CONFIRM", "EXPIRED", "CANCELLED", "STALE"):
            raise ValueError("Unknown decision")
        if (row.get("pauseConfirmed") == "true" and
                (row.get("pauseRetry") != "true" or row["state"] != "CONFIRM"
                 or row["outcome"] not in {"CONFIRM", "CANCELLED", "EXPIRED", "STALE"})):
            raise ValueError("A rescued pause must not be acted on")
        if (row["correct"] + row["unsafe"] != int(row["outcome"] == "ACCEPT")
                or (row["correct"] and not (row["positive"] and row["labelOk"]))
                or (row["labelOk"] and not (row["positive"] and row["outcome"] == "ACCEPT"))
                or (row["parameter"] and not row["positive"])
                or (row["outcome"] == "ACCEPT" and (row.get("veto") == "true" or row.get("acousticVeto") == "true"))
                or (row["outcome"] == "ACCEPT" and loaded["route"] == "WAKE" and not row["wakeVerified"])
                or (loaded["route"] == "WAKE" and row["positive"] and not row["keyword"])
                or (row["wakeVerified"] and row["state"] == "NO_SPEECH")
                or (loaded["route"] == "FILE" and (row["wakeVerified"] or row["keyword"]))
                or (row["outcome"] == "ACCEPT" and row["state"] != "READY")):
            raise ValueError("Contradictory decision")
    return head, config, loaded, cases


def summarize(path):
    head, config, loaded, rows = parse(path)
    pos = [row for row in rows if row["positive"]]
    neg = [row for row in rows if not row["positive"]]
    slots = [row for row in pos if row["parameter"]]
    warm = [r for r in rows[1:] if int(r["asrUs"]) > 0]

    def quantile(key, percentile):
        values = sorted(int(r[key]) for r in warm)
        return values[ceil(percentile * len(values))-1] if values else ""

    def diagnostic(row):
        if row["correct"]:
            return "ok"
        if row["state"] in ("NO_SPEECH", "INCOMPLETE") or row["outcome"] == "EXPIRED":
            return "endpoint"
        if row["state"] == "CONFIRM":
            return "asrConfirm"
        if row.get("acousticVeto") == "true":
            return "acoustic"
        if row.get("disagree") == "true" or (row["outcome"] == "CONFIRM" and int(row["verifyUs"]) > 0):
            return "disagree"
        if int(row["errors"]) != 0:
            return "wordError"
        if row["veto"] == "true":
            return "evidence"
        return "other"

    failures = [diagnostic(row) for row in pos]
    field = path.stem.startswith(("field-", "arm64-field-"))
    if field and (len(rows) not in (30, 60) or any(r["positive"] != (i % 30 < 25) for i, r in enumerate(rows))):
        raise ValueError("Invalid field protocol")

    def field_hits(start, end):
        return sum(r["correct"] for i, r in enumerate(rows) if start <= i % 30 < end) if field else ""
    # Fixed folder order established by vkyc.py, checked before subgroup scoring.
    stop, play = [], []
    if "vkyc-outside" in path.stem:
        if len(neg) != 96 or pos:
            raise ValueError("Invalid VKYC negative-only batch")
    elif "vkyc-" in path.stem:
        stride = 3 if "vkyc-off" in path.stem else 6
        labels = (0,) if stride == 3 else (0, 1)
        if len(rows) != 96 or any(r["positive"] != (i % stride in labels) for i, r in enumerate(rows)):
            raise ValueError("Invalid VKYC layout")
        stop = rows[labels[-1]::stride]
        play = rows[::stride] if stride == 6 else []
    elif path.stem.startswith(("pairs-", "arm64-pairs-")):
        if len(rows) != 100 or any(r["positive"] != (i % 10 < 2) for i, r in enumerate(rows)):
            raise ValueError("Invalid minimal pairs")
        play, stop = rows[::10], rows[1::10]
    return dict(batch=path.stem, model=head["model"], threads=head["threads"], profile=config["profile"],
                route=loaded["route"], count=len(rows), commands=len(pos),
                correct=sum(r["correct"] for r in pos), wrong=sum(r["unsafe"] for r in pos),
                clarify=sum(r["outcome"] == "CONFIRM" for r in pos),
                noSpeech=sum(r["state"] == "NO_SPEECH" for r in pos),
                expired=sum(r["outcome"] == "EXPIRED" for r in rows),
                negatives=len(neg), falseActions=sum(r["unsafe"] for r in neg),
                falsePrompts=sum(r["outcome"] == "CONFIRM" for r in neg),
                stop=len(stop), stopCorrect=sum(r["correct"] for r in stop),
                play=len(play), playCorrect=sum(r["correct"] for r in play),
                mapHits=field_hits(0, 10), musicHits=field_hits(10, 20), appHits=field_hits(20, 25),
                asrCommandErrors=sum(int(r["errors"]) for r in pos),
                commandWords=sum(int(r["words"]) for r in pos),
                slots=len(slots), slotsCorrect=sum(r["correct"] for r in slots),
                keywords=sum(r["keyword"] for r in rows),
                wakeHits=sum(r["keyword"] and r["wakeVerified"] for r in rows),
                falseWake=sum(not r["keyword"] and r["wakeVerified"] for r in rows),
                loadMs=loaded["chainReadyMs"], nluLoadMs=loaded["nluLoadMs"],
                verifyMs=head["verifyMs"], asrLoadMs=head["loadMs"],
                verifyCpuMs=head["verifyCpuMs"], asrLoadCpuMs=head["loadCpuMs"],
                verifyWaitMs=head["verifyWaitMs"], asrLoadWaitMs=head["loadWaitMs"],
                verifyReadKiB=head["verifyReadKiB"], asrReadKiB=head["loadReadKiB"],
                availableKiB=head.get("availableKiB", ""), swapFreeKiB=head.get("swapFreeKiB", ""),
                arenaDisabled=head.get("arenaDisabled", "0"),
                traceSamples=head.get("traceSamples", ""), traceSetupKiB=head.get("traceSetupKiB", ""),
                traceActiveKiB=head.get("traceActiveKiB", ""), traceNativeKiB=head.get("traceNativeKiB", ""),
                traceGapMs=head.get("traceGapMs", ""),
                initialPssKiB=loaded["loadedPssKiB"], maxSamplePssKiB=max(int(r["pssKiB"]) for r in rows),
                maxJavaUsedKiB=max((int(r["javaUsedKiB"]) for r in rows if "javaUsedKiB" in r), default=""),
                maxNativeAllocatedKiB=max((int(r["nativeAllocatedKiB"]) for r in rows
                                           if "nativeAllocatedKiB" in r), default=""),
                after10KiB=rows[9]["pssKiB"] if len(rows) >= 10 else "",
                after50KiB=rows[49]["pssKiB"] if len(rows) >= 50 else "",
                releasedPssKiB=loaded.get("releasedPssKiB", ""),
                firstUs=rows[0]["totalUs"], warmAsrCases=len(warm),
                warmInputMs=sum(int(r["durationMs"]) for r in warm),
                warmTotalUs=sum(int(r["totalUs"]) for r in warm),
                p50Us=quantile("totalUs", .5), p95Us=quantile("totalUs", .95),
                cpuTotalMs=sum(int(r["cpuMs"]) for r in rows),
                asrUs=sum(int(r["asrUs"]) for r in rows), nluUs=sum(int(r["nluUs"]) for r in rows),
                verificationUs=sum(int(r["verifyUs"]) for r in rows),
                acoustic=loaded.get("acoustic", "false"),
                acousticUs=sum(int(r.get("acousticUs", 0)) for r in rows),
                acousticBlocked=sum(r.get("acousticVeto") == "true" for r in rows),
                repeatCalls=sum(int(r.get("repeatPasses", 0)) for r in rows),
                pauseRetries=sum(r.get("pauseRetry") == "true" for r in rows),
                pauseConfirmed=sum(r.get("pauseConfirmed") == "true" for r in rows),
                recoveredCorrect=sum(r.get("recovered") == "true" and r["correct"] for r in rows),
                recoveredUnsafe=sum(r.get("recovered") == "true" and r["unsafe"] for r in rows),
                elevatedFloor=sum(r.get("elevatedFloor") == "true" for r in rows),
                missAcoustic=failures.count("acoustic"),
                shorterInputs=sum(int(r.get("skippedSamples", 0)) > 0 for r in rows),
                skippedMs=sum(int(r.get("skippedSamples", 0)) for r in rows) / 16,
                missEndpoint=failures.count("endpoint"), missAsrConfirm=failures.count("asrConfirm"),
                missDisagree=failures.count("disagree"), missWordError=failures.count("wordError"),
                missEvidence=failures.count("evidence"), missOther=failures.count("other"),
                vadUs=sum(int(r["vadUs"]) for r in rows))


def from_folder(folder):
    with (folder / "manifest.csv").open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    if not records or len({(r["apk"], r["abi"], r["firmware"]) for r in records}) != 1:
        raise ValueError("Empty or mixed APK manifest")
    seen = set()
    for meta in records:
        name = meta["batch"]
        if Path(name).name != name or name in seen:
            raise ValueError("Duplicate or invalid report name")
        seen.add(name)
        path = folder / (name + ".txt")
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta["reportSha"].lower():
            raise ValueError(f"Changed report {name}")
        row = summarize(path)
        if not row["releasedPssKiB"] or row["wrong"] + row["falseActions"] + row["falseWake"] != int(meta["unsafe"]):
            raise ValueError("Incomplete or inconsistent result")
        row.update({key: meta[key] for key in ("revision", "apk", "abi", "sdk", "firmware", "inputSha", "reportSha")})
        row.update({key: meta.get(key, "") for key in ("hostPhysicalKiB", "hostVirtualKiB", "enrollmentSha",
                                                      "hostWindowMs", "hostBusyPct", "hostPagesIn", "hostPageReads")})
        yield row


def repeated(folder, count):
    """Pool only repeats of the same APK, exact fixture and engine settings."""
    groups = defaultdict(list)
    for row in from_folder(folder):
        if row["traceSamples"]:
            raise ValueError("Memory diagnostics cannot be used for latency statistics")
        groups[(row["model"], row["threads"], row["profile"], row["route"], row["inputSha"],
                  row["acoustic"], row["enrollmentSha"], row["arenaDisabled"])].append(row)
    for key, group in groups.items():
        if len(group) != count or count < 2:
            raise ValueError("Incomplete repeated comparison")
        warm, cold, asr_rtf, chain_rtf = [], [], [], []
        for row in group:
            _, _, _, cases = parse(folder / (row["batch"] + ".txt"))
            for r in cases[1:]:
                if int(r["asrUs"]) <= 0:
                    continue
                length = 1000*int(r["durationMs"])
                if length <= 0:
                    raise ValueError("Cannot calculate RTF for an empty recording")
                warm.append(int(r["totalUs"]))
                asr_rtf.append((int(r["asrUs"]) + int(r["verifyUs"])) / length)
                chain_rtf.append(int(r["totalUs"]) / length)
            cold.append(int(row["loadMs"])*1000 + int(row["firstUs"]))
        if len(warm) < 30:
            raise ValueError("Too few warm attempts")

        def column(name):
            return [int(r[name]) for r in group]

        def p95(values):
            return sorted(values)[ceil(.95*len(values))-1]

        ready = column("loadMs")
        cpu = [a+b for a, b in zip(column("verifyCpuMs"), column("asrLoadCpuMs"))]
        wait = [(a+b if min(a, b) >= 0 else -1) for a, b in zip(column("verifyWaitMs"), column("asrLoadWaitMs"))]
        reads = [(a+b if min(a, b) >= 0 else -1) for a, b in zip(column("verifyReadKiB"), column("asrReadKiB"))]
        slow = ready.index(max(ready))
        yield dict(model=key[0], threads=key[1], profile=key[2], route=key[3], runs=count, warm=len(warm),
                   readyP50Ms=median(ready), readyP95Ms=p95(ready), readyMinMs=min(ready),
                   verifyP50Ms=median(column("verifyMs")), asrLoadP50Ms=median(column("asrLoadMs")),
                   nluLoadP50Ms=median(column("nluLoadMs")),
                   coldFirstP50Ms=median(cold)/1000, coldFirstP95Ms=p95(cold)/1000,
                   warmP50Ms=median(warm)/1000, warmP95Ms=p95(warm)/1000,
                   asrRtfP50=round(median(asr_rtf), 4), asrRtfP95=round(p95(asr_rtf), 4),
                   chainRtfP50=round(median(chain_rtf), 4), chainRtfP95=round(p95(chain_rtf), 4),
                   cpuTotalP50Ms=median(column("cpuTotalMs")), loaderCpuP50Ms=median(cpu),
                   loaderWaitP50Ms=median(wait) if min(wait) >= 0 else "",
                   slowest=group[slow]["batch"], slowestLoaderCpuMs=cpu[slow], slowestLoaderWaitMs=wait[slow],
                   slowestLoaderReadKiB=reads[slow], maxLoaderReadKiB=max(reads) if min(reads) >= 0 else "",
                   initialPssP50KiB=median(column("initialPssKiB")),
                   maxSamplePssKiB=max(column("maxSamplePssKiB")),
                   releaseP50KiB=median(column("releasedPssKiB")),
                   minCorrect=min(column("correct")), maxCorrect=max(column("correct")),
                   commandsPerRun=column("commands")[0], expired=sum(column("expired")),
                   wrong=sum(column("wrong")), falseActions=sum(column("falseActions")),
                   falseWake=sum(column("falseWake")), inputSha=key[4], apk=group[0]["apk"],
                   arenaDisabled=group[0]["arenaDisabled"])


def require_field(rows):
    """Check just the held-out command/slot thresholds, never hardware acceptance."""
    limits = {"quiet3": 48, "noise3": 45}
    seen = {}
    for row in rows:
        if not row["batch"].startswith("field-") or row["route"] != "FILE":
            raise ValueError("Use only the two file batches for speakers 05 and 06")
        name = row["batch"].split("-")[1]
        if name in seen or name not in limits:
            raise ValueError("Expected one quiet3 and one noise3 batch")
        if (row["count"], row["commands"], row["negatives"]) != (60, 50, 10):
            raise ValueError("Incomplete field batch")
        seen[name] = row
    if set(seen) != set(limits):
        raise ValueError("Both held-out conditions are required")
    for key in ("apk", "firmware", "abi", "model", "profile", "threads", "acoustic"):
        if len({r[key] for r in rows}) != 1:
            raise ValueError(f"Mixed field settings: {key}")
    if len({r["inputSha"] for r in rows}) != 2:
        raise ValueError("Repeated audio archive")
    for name, row in seen.items():
        if row["wrong"] or row["falseActions"] or row["falseWake"] or row["correct"] < limits[name]:
            raise ValueError(f"Failed held-out action or safety target for {name}")


def pause_groups(cases):
    """One original recording, never 25 independent positive samples."""
    if len(cases) != 25 or not all(r["positive"] and int(r["words"]) == 2 for r in cases):
        raise ValueError("Incomplete pause experiment")
    yield "original", cases[:1]
    for offset, background in ((1, "noise"), (13, "music")):
        for index, db in enumerate((20, 10, 0)):
            start = offset + 4*index
            yield f"{background}{db}", cases[start:start+4]


def pause_report(folder):
    for row in from_folder(folder):
        if not row["batch"].startswith("real-stop-conditions-") or row["route"] != "FILE":
            raise ValueError("Use only the real-stop/conditions suite")
        _, _, _, cases = parse(folder / (row["batch"]+".txt"))
        for name, group in pause_groups(cases):
            yield dict(model=row["model"], profile=row["profile"], threads=row["threads"],
                       condition=name, trials=len(group), exact=sum(int(r["errors"]) == 0 for r in group),
                       exactConfirm=sum(int(r["errors"]) == 0 and r["outcome"] == "CONFIRM" for r in group),
                       confirm=sum(r["outcome"] == "CONFIRM" for r in group),
                       reject=sum(r["outcome"] == "REJECT" for r in group),
                       expired=sum(r["outcome"] == "EXPIRED" for r in group),
                       accepted=sum(r["outcome"] == "ACCEPT" for r in group),
                       inputSha=row["inputSha"], apk=row["apk"], reportSha=row["reportSha"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("reports", type=Path, nargs="+")
    parser.add_argument("--require-zero", action="store_true")
    parser.add_argument("--require-field", action="store_true", help="Score held-out quiet3 and noise3 only")
    parser.add_argument("--pause", action="store_true", help="Group mixes of a single ambiguous pause command")
    parser.add_argument("--repeats", type=int, help="Require N complete runs of each configuration per folder")
    args = parser.parse_args()
    if args.require_field and (args.repeats is not None or any(not p.is_dir() for p in args.reports)):
        parser.error("--require-field needs manifest folders, without --repeats")
    if args.pause:
        if args.require_field or args.repeats is not None or any(not p.is_dir() for p in args.reports):
            parser.error("--pause needs a manifest folder without --require-field or --repeats")
        results = [r for p in args.reports for r in pause_report(p)]
    elif args.repeats is not None:
        results = [r for p in args.reports for r in repeated(p, args.repeats)]
    else:
        results = [r for p in args.reports for r in (from_folder(p) if p.is_dir() else [summarize(p)])]
    if any(row.keys() != results[0].keys() for row in results):
        sys.exit("Report individual files separately from directories with manifests.")
    writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    if args.require_field:
        try:
            require_field(results)
        except ValueError as error:
            sys.exit(str(error))
    if args.require_zero:
        if args.pause and any(r["accepted"] for r in results):
            sys.exit("Unexpected action on ambiguous pause audio")
        if not args.pause and any(r["wrong"] or r["falseActions"] or r["falseWake"] for r in results):
            sys.exit("Unexpected simulated action or wake")
