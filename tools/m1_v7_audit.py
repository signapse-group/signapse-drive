"""Reconcile V6 warnings and acoustic tempo decisions by case, including negative controls."""
import argparse
import csv
from pathlib import Path
import sys
from m1_pilot import read, ROOT, V4C
from regression import score, decision, GROUPS, MATCH

V6APK = "d700a7e0f4261a3abae6c3b878c3baea58dc6980c106bbe25870e40103c32a35"
V7APK = "a5f35edcda8ba65019a44e48e8c01eac518d054c8640a8b9655d11843794c968"
V4APK = "c998f38597dab1985f803e5418807c3fc57b2447a093698ec174fe6251f480c3"


def audit(lab, folders, partial, peer=False):
    version,study,pin,feature = ("v7","v7trim",V7APK,"peer") if peer else ("v6","v6retry",V6APK,"tempo")
    steps = ("Checked","Stable","Supported","Applied") if peer else ("Checked","Supported","Applied")
    with (ROOT/"M1-reference-r.csv").open(encoding="utf-8-sig") as f:
        refs={r["fixture"]:r for r in csv.DictReader(f)}
    apks=set()
    for path in folders:
        new=read(path)
        profile=next(iter(new.values()))[0]["profile"]
        previous=read(lab/"research-joint"/study/f"cold-onnx-{profile}")
        control=read(lab/"research-joint/v4cdual"/f"results-{V4C}-{profile}")
        for key,(info,rows) in new.items():
            ref=refs.pop(key)
            v4,older=control[key]
            prior,old=previous[key]
            if (v4["apk"].lower()!=V4APK or prior["apk"].lower()!=pin
                    or any(v4[k]!=info[k] or prior[k]!=info[k] for k in MATCH+("profile","threads","acoustic"))):
                raise ValueError("Different controls")
            apks.add(info["apk"])
            was={s["group"]:s for s in score(ref,prior,old)}
            baseline=dict(ref,outcomes="".join(map(decision,old)))
            for r,s in zip(score(ref,info,rows),score(baseline,info,rows),strict=True):
                group=r["group"]
                stats=dict.fromkeys(("oldLoss restored stillHeld checked supported applied "
                                     "appliedWrong lostToAsk lostToReject newAskFromReject "
                                     "headOnly tailChanged priorRecovery").split(),0)
                if peer:
                    stats["stable"]=0
                for tag,a,b,c in zip(ref["groups"],older,old,rows,strict=True):
                    if GROUPS[tag]!=group:
                        continue
                    if a["correct"] and not b["correct"]:
                        stats["oldLoss"]+=1
                        stats["restored" if c["correct"] else "stillHeld"]+=1
                    flags=[c[feature+k]=="true" for k in steps]
                    if any(flags[i] and not flags[i-1] for i in range(1,len(flags))):
                        raise ValueError("Broken evidence chain")
                    for k,value in zip(steps,flags):
                        stats[k.lower()]+=int(value)
                    stats["appliedWrong"]+=int(flags[-1] and (c["errors"]!="0" or not c["positive"]))
                    stats["lostToAsk"]+=int(b["correct"] and decision(c)=="C")
                    stats["lostToReject"]+=int(b["correct"] and decision(c)=="R")
                    stats["newAskFromReject"]+=int(decision(b)=="R" and decision(c)=="C")
                    stats["priorRecovery"]+=int(b.get("recoveryApplied")=="true")
                    stats["headOnly"]+=int(c["differentHead"]=="true" and c["differentTail"]=="false")
                    stats["tailChanged"]+=int(c["differentTail"]=="true")
                yield dict(fixture=key,group=group,cases=r["cases"],**{version+"Status":was[group]["status"]},
                           status=r["status"],**{"vs"+version.upper():s["status"]},before=s["before"],after=s["after"],
                           gained=s["gained"],lost=s["lost"],**{version+"Extra":s["extraBefore"]},extra=s["extraAfter"],
                           negative=s["negativePrompts"],**stats,model=info["model"],apk=info["apk"])
    if len(apks)!=1 or (refs and not partial):
        raise ValueError("Mixed or incomplete run")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("folders",type=Path,nargs="+")
    cli.add_argument("--partial",action="store_true")
    cli.add_argument("--peer",action="store_true",help="Compare V8 peer verification against V7")
    args=cli.parse_args()
    result=list(audit(args.lab,args.folders,args.partial,args.peer))
    w=csv.DictWriter(sys.stdout,result[0],lineterminator="\n")
    w.writeheader()
    w.writerows(result)
    if any(r["status"]=="BLOCK" or r["appliedWrong"] for r in result):
        sys.exit("Unexpected decision or unsafe tempo confirmation")
