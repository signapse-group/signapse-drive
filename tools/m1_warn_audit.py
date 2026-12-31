"""Reconcile each warning with frozen V4c, R and the shadow prompt before a rival veto."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import sys

from m1_pilot import ROOT, V4C, read
from regression import GROUPS, MATCH, decision, score


def audit(lab, folders):
    with (ROOT/"M1-reference-r.csv").open(encoding="utf-8-sig") as source:
        refs = {r["fixture"]:r for r in csv.DictReader(source)}
    apks = set()
    for folder, profile in zip(folders, ("BACKGROUND", "PREFIX"), strict=True):
        anchor = read(lab/"research-joint/v4cdual"/f"results-{V4C}-{profile}")
        for key, (info, cases) in read(folder).items():
            apks.add(info["apk"])
            ref = refs.pop(key)
            control, prior = anchor[key]
            if (info["profile"] != profile or control["apk"].lower() !=
                    "c998f38597dab1985f803e5418807c3fc57b2447a093698ec174fe6251f480c3"
                    or control["model"] != "vi-r4-opt" or info["model"] != "vi-r4-ort"
                    or any(control[k]!=info[k] for k in MATCH+("threads","acoustic","profile"))):
                raise ValueError("Changed comparison")
            old_scores = {r["group"]: r for r in score(ref, control, prior)}
            for s in score(ref, info, cases):
                g = s["group"]
                old = old_scores[g]
                count = Counter()
                for tag, a, b in zip(ref["groups"], prior, cases, strict=True):
                    if GROUPS[tag] != g:
                        continue
                    if b.get("rivalVeto") not in ("true","false"):
                        raise ValueError("Uninstrumented report")
                    if b["rivalVeto"] == "true":
                        if (profile != "BACKGROUND" or b["outcome"] != "REJECT" or
                                b["state"] != "READY" or b["acousticVeto"] != "true" or b["disagree"] != "true"):
                            raise ValueError("Contradictory veto")
                        count["vetoNegative" if tag == "N" else "vetoPositive"] += 1
                    previous, current = decision(a), decision(b)
                    if previous != current:
                        if previous == "C":
                            count["askToCorrect" if current=="A" else "askToOther"] += 1
                        if current == "C":
                            count["newAsk"] += 1
                    if previous == "A" and current != "A":
                        count["lost"] += 1
                    if previous != "A" and current == "A":
                        count["gained"] += 1
                if old["status"]!="OK" or s["status"]!="OK" or count:
                    yield dict(fixture=key, group=g, was=old["status"], now=s["status"],
                               v4cCorrect=old["after"], correct=s["after"],
                               v4cExtra=old["extraAfter"], extra=s["extraAfter"],
                               **{k:count[k] for k in "gained lost askToCorrect askToOther newAsk vetoNegative vetoPositive".split()})
    if refs or len(apks)!=1:
        raise ValueError("Incomplete or mixed APK")


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("folders", nargs=2, type=Path)
    args = cli.parse_args()
    rows = list(audit(args.lab,args.folders))
    out = csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    if any(r["now"]=="BLOCK" or r["vetoPositive"] for r in rows):
        sys.exit("Unsafe decision or suppressed valid prompt")
