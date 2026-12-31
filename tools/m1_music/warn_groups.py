"""Join published aggregate CSVs only. Run python tools/m1_music/warn_groups.py v8.

Columns beginning with added refer only to newly prompted cases versus R.
Columns beginning with group cover all trials in the fixture and intent,
including pre-existing prompts, rejections and successful commands. They do
not identify an individual changed case. Do not sum these two populations.
"""
import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2] / "emulator"


def read(path, reference=None):
    with path.open(encoding="utf-8-sig", newline="") as f:
        result = {}
        for row in csv.DictReader(f):
            if reference is not None and row["reference"] != reference:
                continue
            key = row["fixture"], row["group"]
            if key in result:
                raise ValueError(f"Duplicate group in {path.name}")
            result[key] = row
    return result


def summarize(version):
    prefix = ROOT / f"M1-{version}-diff.csv"
    diff = read(prefix, "R")
    audit = read(prefix.with_name(f"M1-{version}-audit.csv"))
    prompts = read(prefix.with_name(f"M1-{version}-prompts.csv"))
    causes = read(prefix.with_name(f"M1-{version}-causes.csv"))
    if (len(diff) != 215 or diff.keys() != audit.keys()
            or len({r["fixture"] for r in diff.values()}) != 66
            or sum(int(r["cases"]) for r in diff.values()) != 4959
            or len({r["apk"] for r in [*diff.values(), *audit.values(), *causes.values()]}) != 1):
        raise ValueError("Mismatched or partial matrix")
    warnings = {k for k,r in diff.items() if r["status"] == "WARN"}
    for source in (prompts, audit):
        if warnings != {k for k,r in source.items() if r["status"] == "WARN"}:
            raise ValueError("Inconsistent warning inventory")
    previous = "v" + str(int(version[1:])-1)
    for key in sorted(warnings):
        ref, delta, trace, cause = (source[key] for source in (diff,prompts,audit,causes))
        if (ref["cases"] != cause["total"] or ref["after"] != cause["correct"]
                or trace["after"] != ref["after"] or trace["extra"] != ref["extraAfter"]
                or int(delta["added"])-int(delta["removed"]) != int(ref["extraAfter"])-int(ref["extraBefore"])
                or int(delta["disagree"])+int(delta["acousticVeto"]) > int(delta["added"])):
            raise ValueError("Inconsistent counts")
        # The two flags have distinct meanings in this build. On an evidence
        # disagreement checkMusic receives no candidate, so it cannot veto it.
        yield dict(fixture=key[0],group=key[1],condition=ref["condition"],
                   previousStatus=trace[previous+"Status"],groupCases=ref["cases"],
                   groupCorrectR=ref["before"],groupCorrect=ref["after"],
                   groupLostVsR=ref["lost"],groupAsksR=ref["extraBefore"],
                   groupAsksPrevious=trace[previous+"Extra"],groupAsks=ref["extraAfter"],
                   addedAsks=delta["added"],removedAsks=delta["removed"],
                   addedFromReject=delta["fromReject"],addedExact=delta["newExact"],
                   addedDisagree=delta["disagree"],addedAcousticVeto=delta["acousticVeto"],
                   addedOther=int(delta["added"])-int(delta["disagree"])-int(delta["acousticVeto"]),
                   groupHeadOnly=trace["headOnly"],groupTailChanged=trace["tailChanged"],
                   groupPeerChecked=trace["checked"],groupPeerStable=trace["stable"],
                   groupPeerSupported=trace["supported"],groupPeerApplied=trace["applied"],
                   groupWordError=cause["wordError"],groupAcousticVeto=cause["acousticVeto"],
                   apk=ref["apk"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("version",nargs="?",default="v8")
    version=parser.parse_args().version
    if not version.startswith("v") or not version[1:].isdigit():
        parser.error("Expected a version like v8")
    rows=list(summarize(version))
    if rows:
        writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
