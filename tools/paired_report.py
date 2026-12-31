"""Compare the same recordings twice. Never export words, slots or speaker IDs."""
import argparse
import csv
from pathlib import Path
import sys

from pipeline_report import from_folder, parse


def index(folder, profile=None, model=None):
    result = {}
    for row in from_folder(folder):
        if profile and row["profile"] != profile:
            continue
        if model and row["model"] != model:
            continue
        key = tuple(row[k] for k in ("inputSha", "threads", "route", "enrollmentSha", "firmware", "abi", "sdk"))
        if not model:
            key += (row["model"],)
        if key in result:
            raise ValueError("Duplicate input. Select a single profile or omit timing repetitions.")
        result[key] = row
    if not result:
        raise ValueError("Empty comparison")
    return result


def changes(left, right):
    if not left or len(left) != len(right):
        raise ValueError("Unmatched trial lengths")
    pairs = list(zip(left, right))
    for a, b in pairs:
        for key in ("caseId", "durationMs", "positive", "parameter", "keyword", "words"):
            if a[key] != b[key]:
                raise ValueError(f"Changed case annotation or order: {key}")
    return dict(gained=sum(b["correct"] and not a["correct"] for a, b in pairs),
                lost=sum(a["correct"] and not b["correct"] for a, b in pairs),
                newUnsafe=sum(b["unsafe"] and not a["unsafe"] for a, b in pairs),
                newFalseWake=sum(not b["keyword"] and b["wakeVerified"] and not a["wakeVerified"] for a, b in pairs),
                changedOutcomes=sum(a["outcome"] != b["outcome"] for a, b in pairs))


def compare(folder, other, before=None, after=None, before_model=None, after_model=None):
    if bool(before_model) != bool(after_model) or bool(before) != bool(after):
        raise ValueError("Specify both sides of a model or profile comparison")
    first, second = index(folder, before, before_model), index(other, after, after_model)
    if first.keys() != second.keys():
        raise ValueError("Different fixtures or execution environments")
    for key, a in first.items():
        b = second[key]
        if not before and not after and a["profile"] != b["profile"]:
            raise ValueError("Specify --before and --after to change profiles")
        left = parse(folder / (a["batch"] + ".txt"))[-1]
        right = parse(other / (b["batch"] + ".txt"))[-1]
        yield dict(batch=b["batch"], before=a["profile"], after=b["profile"],
                   modelBefore=a["model"], modelAfter=b["model"],
                   commands=b["commands"], correctBefore=a["correct"], correctAfter=b["correct"],
                   stopBefore=a["stopCorrect"], stopAfter=b["stopCorrect"], **changes(left, right),
                   negatives=b["negatives"], wrong=b["wrong"], falseActions=b["falseActions"],
                   falseWake=b["falseWake"], promptsBefore=a["falsePrompts"], promptsAfter=b["falsePrompts"],
                   p95BeforeUs=a["p95Us"], p95AfterUs=b["p95Us"],
                   pssBeforeKiB=a["maxSamplePssKiB"], pssAfterKiB=b["maxSamplePssKiB"],
                   inputSha=a["inputSha"], apkBefore=a["apk"], apkAfter=b["apk"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("reference", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--before")
    cli.add_argument("--after")
    cli.add_argument("--before-model")
    cli.add_argument("--after-model")
    args = cli.parse_args()
    if bool(args.before) != bool(args.after):
        cli.error("Both profiles are required for a profile comparison")
    if bool(args.before_model) != bool(args.after_model):
        cli.error("Both models are required for a model comparison")
    rows = list(compare(args.reference, args.candidate, args.before, args.after, args.before_model, args.after_model))
    out = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    if any(r["wrong"] or r["falseActions"] or r["falseWake"] for r in rows):
        sys.exit("Unsafe candidate. Keep the comparison for analysis.")
