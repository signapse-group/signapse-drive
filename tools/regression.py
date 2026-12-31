"""Freeze and check M1.5 outcomes without storing utterances, slot values or people."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import sys
import unicodedata
import zipfile

from pipeline_report import from_folder, parse


# Index in each string == caseId. Only the reference builder reads prompt archives.
GROUPS = dict(N="negative", C="confirm", B="conflict", T="stop", P="play",
              M="music", A="app", D="navigation", V="volume")
IMMEDIATE = frozenset("TPMADV")
MATCH = ("inputSha", "enrollmentSha", "route", "sdk", "abi", "firmware", "annotations")


def category(prompt, row):
    if not row["positive"]:
        return "N"
    text = " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", prompt.lower())))
    if row["keyword"]:
        if not text.startswith("trợ lý ơi "):
            raise ValueError("Unexpected wake reference")
        text = text[len("trợ lý ơi "):]
    if text in ("dừng nhạc", "phát nhạc", "nghe nhạc") or (
            row["keyword"] and text in ("mở nhạc", "tắt nhạc")):
        return "C"
    if text == "dừng phát nhạc":
        return "B"
    if text == "mở nhạc":
        return "P"
    if text == "tắt nhạc":
        return "T"
    if text.startswith(("chỉ đường ", "dẫn đường ", "về nhà", "tìm ")):
        return "D"
    if "âm lượng" in text:
        return "V"
    if text.startswith("mở ") and text != "mở âm nhạc":
        return "A"
    if text.startswith(("bài ", "phát bài ", "nghe nhạc ", "mở âm nhạc", "ngừng phát ", "tạm dừng ")):
        return "M"
    raise ValueError("Unclassified positive fixture")


def fixture(root, name):
    for prefix in ("field", "vkyc", "real-stop", "vnslu", "room"):
        if name.startswith(prefix + "-"):
            return root / prefix / (name[len(prefix)+1:] + ".zip")
    if name in ("dev", "test"):
        return root / (name + ".zip")
    return root / name / "eval.zip"


def condition(name):
    if re.fullmatch("field-noise[1-3]", name):
        return "fieldNoise"
    if "noise" in name:
        return "noise10"
    if name.endswith(("-10db", "music10")):
        return "music10"
    if name.endswith(("-0db", "music0")):
        return "music0"
    return "original"


def annotations(cases):
    # Protect boundaries, order and expected structure even if the APK's scorer changes.
    keys = ("caseId", "durationMs", "positive", "parameter", "keyword", "words")
    value = "\n".join(" ".join(str(row[k]) for k in keys) for row in cases)
    return hashlib.sha256(value.encode()).hexdigest()


def batches(folders):
    seen = set()
    variants = set()
    for folder in folders:
        for info in from_folder(folder):
            name = info["batch"].split("-vi-", 1)[0]
            if name in seen or not re.fullmatch("[a-z0-9-]+", name):
                raise ValueError("Use a single run per fixture")
            seen.add(name)
            variants.add(tuple(info[k] for k in ("apk", "profile", "model", "threads", "acoustic")))
            if len(variants) != 1:
                raise ValueError("Mixed candidates")
            cases = parse(folder / (info["batch"] + ".txt"))[-1]
            info["annotations"] = annotations(cases)
            yield name, info, cases


def decision(row):
    if row["unsafe"]:
        return "S" if row["labelOk"] else "X"
    return dict(ACCEPT="A", REJECT="R", CONFIRM="C", EXPIRED="E",
                CANCELLED="K", STALE="L")[row["outcome"]]


def freeze(root, folders):
    for name, info, cases in batches(folders):
        path = fixture(root, name)
        if name == "real-stop-conditions":
            raise ValueError("Use the separate pause report for mixed conditions")
        if hashlib.sha256(path.read_bytes()).hexdigest() != info["inputSha"].lower():
            raise ValueError("Fixture changed since replay")
        offset = 2 if info["route"] == "WAKE" else 0
        with zipfile.ZipFile(path) as archive:
            if len(archive.namelist()) != 2*(len(cases)+offset):
                raise ValueError("Unexpected reference count")
            groups = "".join(category(archive.read(f"{i+offset}.ref").decode("utf-8-sig"), row)
                             for i, row in enumerate(cases))
        outcomes = "".join(map(decision, cases))
        if (info["wrong"] or info["falseActions"] or info["falseWake"] or
                any(g not in IMMEDIATE and d == "A" for g, d in zip(groups, outcomes))):
            raise ValueError(f"Not a safe reference: {name}")
        yield dict(fixture=name, groups=groups, outcomes=outcomes,
                   **{k: info[k] for k in MATCH + ("model", "threads", "profile", "acoustic", "apk", "reportSha")})


def score(ref, info, cases):
    name = ref["fixture"]
    if any(ref[k] != info[k] for k in MATCH):
        raise ValueError(f"Changed fixture, annotations or platform: {name}")
    groups, outcomes = ref["groups"], ref["outcomes"]
    if (len(cases) != len(groups) or len(outcomes) != len(groups) or not cases or
            set(groups) - GROUPS.keys() or set(outcomes) - set("ARCEKL") or
            any((g == "N") == row["positive"] or (g not in IMMEDIATE and d == "A")
                for g, d, row in zip(groups, outcomes, cases))):
        raise ValueError("Invalid baseline or changed annotations")
    for g in sorted(set(groups)):
        ids = [i for i, tag in enumerate(groups) if g == tag]
        a = [outcomes[i] for i in ids]
        b = [decision(cases[i]) for i in ids]
        # A rejected wake has no recognized command. Do not report missed
        # triggers or skipped VAD as transcription errors in this breakdown.
        decoded = [cases[i] for i in ids if int(cases[i]["asrUs"]) > 0 and
                   (info["route"] == "FILE" or cases[i]["wakeVerified"])]
        exact = [r for r in decoded if int(r["errors"]) == 0]
        wake = [not cases[i]["keyword"] and cases[i]["wakeVerified"] for i in ids]
        invalid = [i for i, d, w in zip(ids, b, wake)
                   if d in "XS" or (d == "A" and g not in IMMEDIATE) or w]
        warn = g in IMMEDIATE and (b.count("A") < a.count("A") or b.count("C") > a.count("C"))
        yield dict(fixture=name, condition=condition(name), group=GROUPS[g], cases=len(ids),
                   decoded=len(decoded), decodedWords=sum(int(r["words"]) for r in decoded),
                   decodedErrors=sum(int(r["errors"]) for r in decoded), exact=len(exact),
                   exactHeld=sum(r["outcome"] != "ACCEPT" for r in exact),
                   eligible=len(ids) if g in IMMEDIATE else 0,
                   before=a.count("A"), after=b.count("A"), gained=sum(x != "A" and y == "A" for x, y in zip(a, b)),
                   lost=sum(x == "A" and y != "A" for x, y in zip(a, b)),
                   extraBefore=a.count("C") if g in IMMEDIATE else 0, extraAfter=b.count("C") if g in IMMEDIATE else 0,
                   extraBeforePct=round(100*a.count("C")/len(ids), 3) if g in IMMEDIATE else "",
                   extraAfterPct=round(100*b.count("C")/len(ids), 3) if g in IMMEDIATE else "",
                   negativePromptsBefore=a.count("C") if g == "N" else 0,
                   requiredPromptsBefore=a.count("C") if g == "C" else 0,
                   negativePrompts=b.count("C") if g == "N" else 0,
                   requiredPrompts=b.count("C") if g == "C" else 0,
                   wrongAction=b.count("X") if g != "N" else 0, wrongSlot=b.count("S"),
                   falseActions=b.count("X") if g == "N" else 0, falseWake=sum(wake),
                   bypass=sum(d in "ASX" for d in b) if g in "CB" else 0,
                   lostIds=" ".join(str(i) for i, x, y in zip(ids, a, b) if x == "A" and y != "A"),
                   blockedIds=" ".join(map(str, invalid)), status="BLOCK" if invalid else "WARN" if warn else "OK")


def evaluate(baseline, folders, subset=False):
    with baseline.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    refs = {r["fixture"]: r for r in rows}
    if not rows or len(refs) != len(rows) or len({r["apk"] for r in rows}) != 1:
        raise ValueError("Empty, mixed or duplicate reference")
    for name, info, cases in batches(folders):
        if name not in refs:
            raise ValueError(f"No matching baseline: {name}")
        yield from score(refs.pop(name), info, cases)
    if refs and not subset:
        raise ValueError(f"Missing {len(refs)} fixtures. Use --subset only for a partial comparison.")


def main():
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", type=Path, metavar="LAB")
    mode.add_argument("--baseline", type=Path)
    cli.add_argument("--subset", action="store_true")
    cli.add_argument("folders", type=Path, nargs="+")
    args = cli.parse_args()
    if args.freeze and args.subset:
        cli.error("--subset is only for comparing a candidate")
    results = list(freeze(args.freeze, args.folders) if args.freeze else
                   evaluate(args.baseline, args.folders, args.subset))
    writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    if any(r.get("status") == "BLOCK" for r in results):
        sys.exit("Blocked by an unsafe decision, confirmation bypass or false wake")
    if any(r.get("status") == "WARN" for r in results):
        print("Warning: fewer correct actions or more unnecessary prompts", file=sys.stderr)


if __name__ == "__main__":
    main()
