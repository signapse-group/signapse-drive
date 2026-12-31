"""Instantaneous right-context trial. Original full history, no cut before keyword."""
from dsp_dev import REPO,broadband,confirm,digest,models,np,proposals,recognizer,scores
from rates_dev import stretch
import csv,sys,zipfile
from pathlib import Path


def views(y,ms):
    x=stretch(y,38)
    return np.pad(x,(0,16*ms)) if ms else x


def compare(root):
    student,teacher=models(root)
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
                    misses.append((at,a,b))
            for ms in (0,200,400,800):
                calls=0
                events=[]
                for at,a,b in misses:
                    calls+=1
                    if confirm(rec,views(a,ms)):
                        calls+=1
                        if confirm(rec,views(b,ms)):
                            events.append(at//64000)
                marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
                hits=set(events)&marks
                if not ms:
                    base=hits
                yield dict(block=key,padding=ms,calls=calls,hits=len(hits),
                           false=len(events)-len(hits),gained=len(hits-base),lost=len(base-hits),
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
