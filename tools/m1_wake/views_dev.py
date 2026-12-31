"""Fixed replay filters on candidates that failed direct verification in development."""
from rates_dev import rates,stretch
from dsp_dev import REPO,broadband,confirm,digest,models,np,proposals,recognizer,scores
import csv, sys, zipfile
from pathlib import Path


def effect(y,mode):
    if mode=="base":
        return y
    if mode=="low":
        return np.convolve(y,[.25,.5,.25],mode="same").astype("f")
    if mode=="high":
        return (y-np.convolve(y,np.ones(81)/81,mode="same")).astype("f")
    if mode=="boost":
        return np.clip(y*.85/max(.001,np.max(abs(y))),-1,1).astype("f")
    if mode=="repeat":
        return np.concatenate([y,y[-16000:]])
    return y


def compare(root):
    student, teacher=models(root)
    rec=recognizer(root)
    with (REPO/"emulator/M1-stream-r-humandev.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    for row in sorted(rows,key=lambda r:r["block"]!="humandevnoise"):
        key=row["block"]
        source=root/"stream"/(key+".zip")
        if not key.startswith("humandev") or digest(source)!=row["inputSha"].lower():
            raise ValueError("Unexpected split")
        with zipfile.ZipFile(source) as z:
            x=np.frombuffer(z.read("audio.pcm"),"<i2").astype("f")/32768
            p,q=[np.fromiter(scores(x,w),dtype="f") for w in (teacher,student)]
            misses=[]
            for at in proposals(x,p,q,3):
                a=x[max(0,at-24000):at+24800]
                b=x[max(0,at-24000):at+28000]
                if broadband(a) and not (confirm(rec,a) and confirm(rec,b)):
                    misses.append(at)
            original=set()
            for mode,shift,step in (("base",0,38),("low",0,38),("high",0,38),("boost",0,38),
                                    ("extend",400,38),("extend",400,40),("extend",800,38),("extend",800,40)):
                events=[]
                checks=0
                for at in misses:
                    begin=max(0,at-24000)
                    end=at+28000+16*shift
                    if end>len(x):continue
                    def test(stop):
                        y=effect(x[begin:stop],mode)
                        return confirm(rec,stretch(y,step) if step!=40 else y)
                    checks+=1
                    if test(end-3200):
                        checks+=1
                        if test(end):
                            events.append(at//64000)
                marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
                hits=set(events)&marks
                if mode=="base":
                    original=hits
                yield dict(block=key,mode=mode,shift=shift,rate=step,proposals=len(misses),checks=checks,
                           hits=len(hits),false=len(events)-len(hits),gained=len(hits-original),lost=len(original-hits),
                           inputSha=row["inputSha"])


if __name__=="__main__":
    lab=Path(sys.argv[1]).resolve()
    if lab.is_relative_to(REPO):
        raise ValueError("Private Lab required")
    writer=None
    for row in compare(lab):
        if not writer:
            writer=csv.DictWriter(sys.stdout,row,lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
