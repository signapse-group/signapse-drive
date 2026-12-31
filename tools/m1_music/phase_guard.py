"""Four phase check of the unchanged R music verifier. Shadow scores only."""
from recovery import Path,sys,batches,fixture,sha,yield_to_emulator,np,words,TARGETS,csv,zipfile
from study import PRIMARY,ALTERNATE,read_model,features,scores,TOOLS
from safety import recordings,variants,simulated,instrumental,HOLD
from compare_music import relative_floor
from regression import GROUPS,score
from collections import Counter
import argparse

APK="a5f35edcda8ba65019a44e48e8c01eac518d054c8640a8b9655d11843794c968"
COUNT="cases supported wrong weak hard peer phase recovered extraWrong".split()


def params(lab):
    paths=lab/"music-veto.f32",lab/"music-veto-bed.f32"
    if tuple(map(sha,paths))!=(PRIMARY,ALTERNATE): raise ValueError("Acoustic model mismatch")
    return tuple(map(read_model,paths))


def classify(models,x):
    # No audio is discarded. The original frame shift is 160 samples.
    x=np.asarray(x,dtype="f")
    raised=relative_floor(x.astype(float))>=.2
    points=[scores(features(x)[None],p)[0,:2] for p in models]
    base,peer=points[::-1] if raised else points
    base=base.copy()
    if raised:
        base[(base<.8)&(peer<.2)]=0.
    candidates=(base>=.2)&(base<.8)&(peer>=.8)
    support=np.zeros(2,dtype=bool)
    if candidates.any() and len(x)<=192000-160:
        # Score on a uniform quarter-hop grid. Three additional views must
        # all pass at .8 and the average over all four views must also pass.
        fx=np.stack([features(np.pad(x,(left,160-left))) for left in (40,80,120)])
        values=scores(fx,models[int(raised)])[:,:2]
        support=candidates & np.all(values>=.8,axis=0) & ((values.sum(axis=0)+base)/4>=.8)
    return base,peer,support


def assess(row,base,peer,extra,target):
    row["cases"]+=1
    for k in (0,1):
        right=target==k
        if base[k]>=.8: row["supported" if right else "wrong"]+=1
        if right:
            row["weak"]+=int(.2<=base[k]<.8)
            row["hard"]+=int(base[k]<.2)
            row["peer"]+=int(.2<=base[k]<.8 and peer[k]>=.8)
        if extra[k]:
            row["phase"]+=1
            row["recovered" if right else "extraWrong"]+=1


def dev(lab,held):
    models=params(lab)
    path,=lab.glob("music-24s-*.wav")
    if sha(path)!=HOLD: raise ValueError("Unexpected music bed")
    bed=instrumental(path)
    rng=np.random.default_rng(81927)
    stats={}
    for split,speaker,key,target,signal in recordings(lab):
        yield_to_emulator()
        if split!=("test" if held else "validation"): continue
        for mode,x in variants(signal,bed,rng):
            row=stats.setdefault((mode,("play","stop","device")[target]),Counter())
            assess(row,*classify(models,x),target)
    if not held:
        for name,target,signal in simulated(lab):
            for mode,x in variants(signal,bed,rng):
                yield_to_emulator()
                row=stats.setdefault((mode,name),Counter())
                assess(row,*classify(models,x),target)
    for (mode,group),row in sorted(stats.items()):
        yield dict(mode=mode,group=group,**{k:row[k] for k in COUNT})


def audit(lab):
    models=params(lab)
    with (TOOLS.parent/"emulator/M1-reference-r.csv").open(encoding="utf-8-sig") as f:
        refs={r["fixture"]:r for r in csv.DictReader(f)}
    for profile in ("BACKGROUND","PREFIX"):
        for name,info,cases in batches([lab/"research-joint/v7trim"/f"cold-onnx-{profile}"]):
            yield_to_emulator()
            ref=refs.pop(name)
            path=fixture(lab,name)
            if (info["apk"].lower()!=APK or info["model"]!="vi-r4-opt" or
                info["profile"]!=profile or sha(path)!=info["inputSha"].lower()):
                raise ValueError("Changed V7 replay")
            warned={s["group"] for s in score(ref,info,cases) if s["status"]=="WARN"}
            stats={}
            with zipfile.ZipFile(path) as z:
                for i,r in enumerate(cases):
                    g=GROUPS[ref["groups"][i]]
                    alert=(r["outcome"]=="CONFIRM" and ref["outcomes"][i]!="C" and g in warned)
                    if not alert and r["acousticVeto"]!="true": continue
                    key=(g,int(alert),r["outcome"])
                    row=stats.setdefault(key,Counter())
                    row["n"]+=1
                    if profile=="PREFIX":
                        row["wake"]+=1
                        continue
                    if r["disagree"]=="true":
                        row["disagree"]+=1
                        a,b=r["differentHead"]=="true",r["differentTail"]=="true"
                        row["both" if a and b else "headOnly" if a else "tailOnly"]+=1
                    row["veto"]+=int(r["acousticVeto"]=="true")
                    x=np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype("f")/32768
                    base,peer,extra=classify(models,x)
                    # References are read after scoring, never by classify().
                    refwords=words(z.read(f"{i}.ref").decode("utf-8-sig"))
                    target=TARGETS.index(refwords) if refwords in TARGETS else 2
                    assess(row,base,peer,extra,target)
                    if r["errors"]!="0" and extra.any(): row["unverified"]+=1
            for (g,alert,outcome),row in sorted(stats.items()):
                yield dict(fixture=name,group=g,warn=alert,outcome=outcome,**{k:row[k] for k in (
                    "n wake veto disagree headOnly tailOnly both unverified".split()+COUNT)})
    if refs: raise ValueError("Incomplete replay")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("lab",type=Path)
    parser.add_argument("mode",choices=["dev","held","audit"])
    args=parser.parse_args()
    yield_to_emulator()
    lab=args.lab.resolve()
    rows=list(audit(lab) if args.mode=="audit" else dev(lab,args.mode=="held"))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["extraWrong"] or r.get("unverified") for r in rows):
        sys.exit("Unsafe shadow evidence")
