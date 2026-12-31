"""Check alternative ASR views only on rejected, broadband CNN proposals in dev."""
from dsp_dev import *
import collections


def warp(x, step):
    # Interpolate by an integer ratio, with no leading trim and no external samples.
    at = np.arange(0,(len(x)-1)*20,step)
    pos, frac = np.divmod(at,20)
    return ((x[pos]*(20-frac)+x[pos+1]*frac)/20).astype("f")


def trial(root):
    student,teacher=models(root)
    rec=recognizer(root)
    with (REPO/"emulator/M1-stream-r-humandev.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    for row in rows[::-1]:
        key=row["block"]
        source=root/"stream"/(key+".zip")
        if not key.startswith("humandev") or digest(source)!=row["inputSha"].lower():
            raise ValueError("Unexpected split")
        with zipfile.ZipFile(source) as z:
            x=np.frombuffer(z.read("audio.pcm"),"<i2").astype("f")/32768
            p,q=[np.fromiter(scores(x,w),dtype="f") for w in (teacher,student)]
            variants={"early":lambda x:x[:-4800], "warp95":lambda x:warp(x,19),
                      "warp105":lambda x:warp(x,21), "warp110":lambda x:warp(x,22),
                      "warp90":lambda x:warp(x,18)}
            counts=collections.Counter()
            results={k:[] for k in variants}
            for at in proposals(x,p,q,3):
                a=x[max(0,at-24000):at+24800]
                if not broadband(a):
                    continue
                b=x[max(0,at-24000):at+28000]
                if confirm(rec,a) and confirm(rec,b):
                    continue
                for key2,fn in variants.items():
                    counts[key2]+=1
                    if confirm(rec,fn(a)):
                        counts[key2]+=1
                        if confirm(rec,fn(b)):
                            results[key2].append(at//64000)
            marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
            for k, add in results.items():
                hits=len(set(add)&marks)
                yield dict(block=key,variant=k,addedCalls=counts[k],addedHits=hits,
                           false=len(add)-hits,inputSha=row["inputSha"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    lab=cli.parse_args().lab.resolve()
    if lab.is_relative_to(REPO):
        cli.error("Private Lab required")
    writer=None
    for record in trial(lab):
        if not writer:
            writer=csv.DictWriter(sys.stdout,record,lineterminator="\n")
            writer.writeheader()
        writer.writerow(record)
        sys.stdout.flush()
