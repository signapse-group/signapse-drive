"""Reconcile V5 warnings and actual V4c losses by case, including negative controls."""
import argparse
import csv
from pathlib import Path
import sys
from m1_pilot import read, ROOT, V4C
from regression import score, decision, GROUPS, MATCH

V5APK = "f5005cc80f18767a9f87e94cad39664a898b42506fbbe05637b48b448f466cee"
V4APK = "c998f38597dab1985f803e5418807c3fc57b2447a093698ec174fe6251f480c3"


def audit(lab, folders, partial):
    with (ROOT/"M1-reference-r.csv").open(encoding="utf-8-sig") as f:
        refs={r["fixture"]:r for r in csv.DictReader(f)}
    apks=set()
    for path in folders:
        new=read(path)
        profile=next(iter(new.values()))[0]["profile"]
        previous=read(lab/"research-joint/v5align"/f"cold-ort-{profile}")
        control=read(lab/"research-joint/v4cdual"/f"results-{V4C}-{profile}")
        for key,(info,rows) in new.items():
            ref=refs.pop(key)
            v4,older=control[key]
            v5,old=previous[key]
            if (v4["apk"].lower()!=V4APK or v5["apk"].lower()!=V5APK
                    or any(v4[k]!=info[k] or v5[k]!=info[k] for k in MATCH+("profile","threads","acoustic"))):
                raise ValueError("Different controls")
            apks.add(info["apk"])
            was={s["group"]:s for s in score(ref,v5,old)}
            baseline=dict(ref,outcomes="".join(map(decision,old)))
            for r,s in zip(score(ref,info,rows),score(baseline,info,rows),strict=True):
                group=r["group"]
                stats=dict.fromkeys(("oldLoss restored stillHeld checked supported applied "
                                     "appliedWrong lostToAsk lostToReject newAskFromReject "
                                     "headOnly tailChanged priorRivalVeto").split(),0)
                for tag,a,b,c in zip(ref["groups"],older,old,rows,strict=True):
                    if GROUPS[tag]!=group:
                        continue
                    if a["correct"] and not b["correct"]:
                        stats["oldLoss"]+=1
                        stats["restored" if c["correct"] else "stillHeld"]+=1
                    flags=[c["recovery"+k]=="true" for k in ("Checked","Supported","Applied")]
                    if flags[2] and not flags[1] or flags[1] and not flags[0]:
                        raise ValueError("Broken evidence chain")
                    for k,value in zip(("checked","supported","applied"),flags):
                        stats[k]+=int(value)
                    stats["appliedWrong"]+=int(flags[2] and (c["errors"]!="0" or not c["positive"]))
                    stats["lostToAsk"]+=int(b["correct"] and decision(c)=="C")
                    stats["lostToReject"]+=int(b["correct"] and decision(c)=="R")
                    stats["newAskFromReject"]+=int(decision(b)=="R" and decision(c)=="C")
                    stats["priorRivalVeto"]+=int(b.get("rivalVeto")=="true")
                    stats["headOnly"]+=int(c["differentHead"]=="true" and c["differentTail"]=="false")
                    stats["tailChanged"]+=int(c["differentTail"]=="true")
                yield dict(fixture=key,group=group,cases=r["cases"],v5Status=was[group]["status"],
                           status=r["status"],vsV5=s["status"],before=s["before"],after=s["after"],
                           gained=s["gained"],lost=s["lost"],v5Extra=s["extraBefore"],extra=s["extraAfter"],
                           negative=s["negativePrompts"],**stats,model=info["model"],apk=info["apk"])
    if len(apks)!=1 or (refs and not partial):
        raise ValueError("Mixed or incomplete run")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("folders",type=Path,nargs="+")
    cli.add_argument("--partial",action="store_true")
    args=cli.parse_args()
    result=list(audit(args.lab,args.folders,args.partial))
    w=csv.DictWriter(sys.stdout,result[0],lineterminator="\n")
    w.writeheader()
    w.writerows(result)
    if any(r["status"]=="BLOCK" or r["appliedWrong"] for r in result):
        sys.exit("Unexpected decision or unsafe recovery")
