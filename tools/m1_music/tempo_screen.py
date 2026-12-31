"""Optional risk screen on the V6 FILE matrix. Only replay existing disagreements.

The broad replay was stopped early. For the finished paired diagnostic and
warning counts use disputes_v6.py and disputes-v6.csv instead.
"""
from disputes_v6 import (APK, engine, kind, stretched, Path, sys, sha, np, csv, zipfile,
                         batches, fixture, words, TARGETS, yield_to_emulator)
from study import PRIMARY,ALTERNATE,read_model,features,scores
from collections import Counter


def screen(lab):
    decode=engine(lab)
    paths=lab/"music-veto.f32",lab/"music-veto-bed.f32"
    if tuple(map(sha,paths))!=(PRIMARY,ALTERNATE):
        raise ValueError("Wrong acoustic weights")
    params=tuple(map(read_model,paths))
    root=lab/"research-joint/v6retry"
    for series in ("BACKGROUND","room"):
        for name,info,cases in batches([root/f"cold-onnx-{series}"]):
            path=fixture(lab,name)
            if (info["apk"].lower()!=APK or info["model"]!="vi-r4-opt" or
                info["profile"]!="BACKGROUND" or sha(path)!=info["inputSha"].lower()):
                raise ValueError("Changed fixture")
            row=Counter()
            with zipfile.ZipFile(path) as z:
                for i,r in enumerate(cases):
                    yield_to_emulator()
                    row["cases"]+=1
                    if (r["disagree"]!="true" or r["state"]!="READY" or
                            r["recoveryChecked"]!="false" or r["recovered"]!="false"):
                        continue
                    if int(r["segments"])!=1 or int(r["skippedSamples"]):
                        continue
                    x=np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype("f")/32768
                    if len(x)>80000: continue
                    row["full"]+=1
                    fx=features(x)[None]
                    low=np.minimum(*[scores(fx,p)[0,:2] for p in params])
                    if not (low>=.8).any(): continue
                    row["strong"]+=1
                    phase=100 if len(x)<=32000 else 0
                    a=decode(x,phase)
                    if a not in TARGETS or low[TARGETS.index(a)]<.8: continue
                    row["candidate"]+=1
                    b=decode(x,200)
                    if kind(a,b) not in ("missing","head","noun"): continue
                    row["checked"]+=1
                    if not all(decode(stretched(x,percent),phase)==a for percent in (95,105)): continue
                    row["supported"]+=1
                    # Score only after all inferences. SmartRoom has no immediate action.
                    target=words(z.read(f"{i}.ref").decode("utf-8-sig"))
                    row["wrong"]+=int(a!=target or series=="room")
                    row["wasConfirmed"]+=int(r["outcome"]=="CONFIRM")
                    row["wasAccepted"]+=int(r["outcome"]=="ACCEPT")
            yield dict(fixture=name,**{k:row[k] for k in (
                "cases full strong candidate checked supported wrong wasConfirmed wasAccepted").split()})


if __name__=="__main__":
    failures=0
    writer=None
    for row in screen(Path(sys.argv[1]).resolve()):
        if writer is None:
            writer=csv.DictWriter(sys.stdout,row,lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
        failures+=row["wrong"]
    if failures:
        sys.exit("Unsafe proposal")
