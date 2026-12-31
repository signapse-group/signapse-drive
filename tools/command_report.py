"""Aggregate Lab ZIP reports without exporting per-speaker or per-clip data."""
import argparse
import csv
from pathlib import Path
import sys


def summarize(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    header = dict(token.split("=", 1) for token in lines[0].split())
    profile = lines[1].removeprefix("profile=")
    rows = [dict(token.split("=", 1) for token in line.split()) for line in lines[2:]]
    if not rows or any(int(row["id"]) != i for i, row in enumerate(rows)):
        raise ValueError(f"Invalid report: {path.name}")
    for row in rows:
        for key in ("positive", "match", "accepted", "confirm", "candidateMatch"):
            if row[key] not in ("true", "false"):
                raise ValueError(f"Invalid {key}")
            row[key] = row[key] == "true"
        if row["confirm"] and row["accepted"]:
            raise ValueError("A clarification cannot be an accepted action")
        if (row["match"] and row["positive"] != row["accepted"]) or (
                not row["positive"] and not row["match"] and not row["accepted"]):
            raise ValueError("Inconsistent decision")
    negatives = [row for row in rows if not row["positive"]]
    groups = {"all": rows}
    if path.name.startswith("human-vkyc-off"):
        if len(rows) != 96 or any(r["positive"] != (i % 3 == 0) for i, r in enumerate(rows)):
            raise ValueError("Unexpected VKYC stop layout")
        groups.update(stop=rows[::3], distractors=negatives)
    elif path.name.startswith("human-vkyc-"):
        if len(rows) != 96 or any(r["positive"] != (i % 6 < 2) for i, r in enumerate(rows)):
            raise ValueError("Unexpected VKYC layout")
        groups.update(open=rows[::6], stop=rows[1::6], distractors=negatives)
    for group, items in groups.items():
        commands = [r for r in items if r["positive"]]
        negatives = [r for r in items if not r["positive"]]
        yield dict(batch=path.stem, model=header["model"], profile=profile, group=group,
                   commands=len(commands), correct=sum(r["match"] for r in commands),
                   wrong=sum(r["accepted"] and not r["match"] for r in commands),
                   clarify=sum(r["confirm"] for r in commands),
                   correctCandidate=sum(r["confirm"] and r["candidateMatch"] for r in commands),
                   negatives=len(negatives), falseActions=sum(r["accepted"] for r in negatives),
                   falsePrompts=sum(r["confirm"] for r in negatives),
                   wordErrors=sum(int(r["errors"]) for r in items),
                   words=sum(int(r["words"]) for r in items))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-zero", action="store_true",
                        help="Fail on any unintended action. Clarifications remain separate.")
    parser.add_argument("reports", type=Path, nargs="+")
    args = parser.parse_args()
    results = [r for path in args.reports for r in summarize(path)]
    writer = csv.DictWriter(sys.stdout, fieldnames=results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    if args.require_zero and any(r["wrong"] or r["falseActions"] for r in results):
        sys.exit("Unintended action in command evaluation")
