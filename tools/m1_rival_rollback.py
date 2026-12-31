"""Check the separate Android rollback build on exactly the affected fixtures."""
import argparse
import csv
from pathlib import Path
import sys

from m1_pilot import read
from regression import MATCH
from paired_report import changes


def compare(original, rollback):
    baseline, plain = read(original), read(rollback)
    required = {key for key, (_, rows) in baseline.items()
                if any(row["rivalVeto"] == "true" for row in rows)}
    if not required or not required.issubset(plain):
        raise ValueError("Include every fixture that exercised the veto")
    for name, (info, current) in plain.items():
        ref, previous = baseline[name]
        if info["apk"] == ref["apk"] or any(info[k] != ref[k] for k in MATCH+("model","profile","threads","acoustic")):
            raise ValueError("Expected matched inputs across distinct builds")
        if any("rivalVeto" in r for r in current):
            raise ValueError("Rollback still has the experimental filter")
        delta = changes(previous, current)
        restored = [0,0]
        unexpected = 0
        for a,b in zip(previous,current,strict=True):
            veto = a["rivalVeto"]=="true"
            if veto and a["outcome"]=="REJECT" and b["outcome"]=="CONFIRM":
                restored[int(a["positive"])] += 1
            elif veto or a["outcome"]!=b["outcome"]:
                unexpected += 1
        yield dict(fixture=name, cases=len(current), restoredValid=restored[1], restoredNegative=restored[0],
                   unexpected=unexpected, **delta, wrong=info["wrong"], falseActions=info["falseActions"],
                   before=ref["apk"], after=info["apk"], inputSha=info["inputSha"],
                   originalReport=ref["reportSha"], newReport=info["reportSha"])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("original",type=Path)
    parser.add_argument("rollback",type=Path)
    args = parser.parse_args()
    rows = list(compare(args.original,args.rollback))
    writer = csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["unexpected"] or r["lost"] or r["wrong"] or r["falseActions"] or r["newFalseWake"] for r in rows):
        sys.exit("Unexpected rollback difference")
