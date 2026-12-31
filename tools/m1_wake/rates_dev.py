"""Screen a single replacement view against the V6 retry on development streams."""
from dsp_dev import REPO, broadband, confirm, digest, models, np, proposals, recognizer, scores
import argparse
import csv
from pathlib import Path
import sys
import zipfile


def stretch(x, rate):
    at = np.arange(0, (len(x)-1)*40, rate)
    pos, frac = np.divmod(at, 40)
    return ((x[pos]*(40-frac)+x[pos+1]*frac)/40).astype("f")


def rates(x, policy):
    if policy=="phase":
        return np.pad(stretch(x,38),(320,0))
    if policy=="cubic":
        at = np.arange(0,(len(x)-1)*40,38)
        i, frac=np.divmod(at, 40)
        u=frac/40
        a,b,c,d=x[np.maximum(i-1,0)].astype(float),x[i].astype(float),x[i+1].astype(float),x[np.minimum(i+2,len(x)-1)].astype(float)
        return (b+.5*u*(c-a+u*(2*a-5*b+4*c-d+u*(3*(b-c)+d-a)))).astype("f")
    return stretch(x,int(policy))


def probe(lab):
    student, teacher=models(lab)
    rec=recognizer(lab)
    with (REPO/"emulator/M1-stream-r-humandev.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    for row in sorted(rows,key=lambda r:r["block"]!="humandevnoise"):
        key=row["block"]
        source=lab/"stream"/(key+".zip")
        if not key.startswith("humandev") or digest(source)!=row["inputSha"].lower():
            raise ValueError("Unexpected split")
        with zipfile.ZipFile(source) as z:
            x=np.frombuffer(z.read("audio.pcm"),"<i2").astype("f")/32768
            p,q=[np.fromiter(scores(x,w),dtype="f") for w in (teacher,student)]
            rejected=[]
            for at in proposals(x,p,q,3):
                a=x[max(0,at-24000):at+24800]
                b=x[max(0,at-24000):at+28000]
                if broadband(a) and not (confirm(rec,a) and confirm(rec,b)):
                    rejected.append((at,a,b))
            original=set()
            for policy in ("38","37","39","41","43","phase","cubic","42"):
                events=[]
                checks=0
                for at,a,b in rejected:
                    checks+=1
                    if confirm(rec,rates(a,policy)):
                        checks+=1
                        if confirm(rec,rates(b,policy)):
                            events.append(at//64000)
                marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
                hits=set(events)&marks
                if policy=="38":
                    original=hits
                yield dict(block=key,rate=policy,proposals=len(rejected),checks=checks,hits=len(hits),false=len(events)-len(hits),
                           gained=len(hits-original),lost=len(original-hits),inputSha=row["inputSha"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    lab=cli.parse_args().lab.resolve()
    if lab.is_relative_to(REPO):
        cli.error("Private Lab required")
    writer=None
    for row in probe(lab):
        if not writer:
            writer=csv.DictWriter(sys.stdout,row,lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
