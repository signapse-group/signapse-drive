"""Recheck M1.5 warning groups and prompt transitions. No text or recording IDs."""
import argparse
import csv
from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from regression import GROUPS, batches, decision, score


def inventory(root, folder):
    ref_file = TOOLS.parent / "emulator/M1-reference-r.csv"
    with ref_file.open(encoding="utf-8-sig") as f:
        ref = {r["fixture"]: r for r in csv.DictReader(f)}
    counted, apks = set(), set()
    for route, baseline in [("BACKGROUND", "matrix"), ("PREFIX", "prefix")]:
        old = {name: (info, rows) for name, info, rows in batches([root/f"m15-r-{baseline}"])}
        for name, info, rows in batches([folder[route]]):
            if name in counted:
                raise ValueError("Repeated batch")
            counted.add(name)
            apks.add(info["apk"])
            r = ref[name]
            prev_info, prev = old[name]
            if prev_info["reportSha"] != r["reportSha"] or info["profile"] != route:
                raise ValueError("Unexpected reference or profile")
            for group in score(r, info, rows):
                tag = group["group"]
                indexes = [i for i, g in enumerate(r["groups"]) if GROUPS[g] == tag]
                new = [i for i in indexes if decision(prev[i]) != "C" and decision(rows[i]) == "C"]
                gone = [i for i in indexes if decision(prev[i]) == "C" and decision(rows[i]) != "C"]
                if not new and not gone and group["status"] == "OK":
                    continue
                def flags(key):
                    return sum(rows[i][key] == "true" for i in new)
                yield dict(fixture=name, group=tag, status=group["status"], gained=group["gained"],
                           lost=group["lost"], added=len(new), removed=len(gone),
                           removedToCorrect=sum(rows[i]["correct"] for i in gone),
                           fromReject=sum(decision(prev[i])=="R" for i in new),
                           oldExact=sum(prev[i]["errors"]=="0" for i in new),
                           newExact=sum(rows[i]["errors"]=="0" for i in new),
                           speechConfirm=sum(rows[i]["state"]=="CONFIRM" for i in new),
                           pauseConfirmed=flags("pauseConfirmed"), disagree=flags("disagree"),
                           veto=flags("veto"), acousticVeto=flags("acousticVeto"),
                           elevatedFloor=flags("elevatedFloor"))
    if counted != ref.keys() or len(apks) != 1:
        raise ValueError("Incomplete matrix or mixed APKs")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("background", type=Path)
    cli.add_argument("prefix", type=Path)
    args = cli.parse_args()
    rows = list(inventory(args.lab, {"BACKGROUND": args.background, "PREFIX": args.prefix}))
    if rows:
        writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
