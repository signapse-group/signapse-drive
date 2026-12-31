"""Development-only DSP screening. No ASR prompts or label-dependent branching."""
from alignment import models, proposals, scores, recognizer, confirm, REPO, digest
import argparse
import csv
from pathlib import Path
import sys
import zipfile
import numpy as np

N = 512
HOP = 256
WINDOW = np.sin(np.pi*(np.arange(N)+.5)/N)


def broadband(x):
    frames = x[-24000:].reshape(-1,320)
    energy = np.mean(frames**2)
    if energy <= 0:
        return False
    diff = np.diff(frames,n=2,axis=1)
    power = np.mean(diff**2,axis=1)/6
    return np.partition(power,15)[15] > energy*.006


def wiener(x):
    padded = np.pad(x,(HOP,N))
    ff = np.lib.stride_tricks.sliding_window_view(padded,N)[::HOP]
    z = np.fft.rfft(ff*WINDOW)
    p = np.abs(z)**2
    # Use only frames in the final 1.5 s to avoid assuming digital silence
    # is representative of the road. Retain all pre-onset samples in ASR.
    floor = np.partition(p[-94:],18,axis=0)[18]
    gain = np.maximum(.125,1-5*floor/(p+1e-12))
    data = np.fft.irfft(z*gain)*WINDOW
    out = np.zeros_like(padded,dtype=float)
    for k, row in enumerate(data):
        out[k*HOP:k*HOP+N] += row
    return out[HOP:HOP+len(x)].astype("f")


def screen(root):
    student,teacher=models(root)
    rec = recognizer(root)
    with (REPO/"emulator/M1-stream-r-humandev.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for row in sorted(rows,key=lambda r: r["block"]!="humandevnoise"):
        key=row["block"]
        source=root/"stream"/(key+".zip")
        if not key.startswith("humandev") or digest(source)!=row["inputSha"].lower():
            raise ValueError("Unexpected split")
        with zipfile.ZipFile(source) as z:
            x=np.frombuffer(z.read("audio.pcm"),"<i2").astype("f")/32768
            p,q=[np.fromiter(scores(x,w),dtype="f") for w in (teacher,student)]
            added, original = [], []
            checks=retry=noisy=0
            for at in proposals(x,p,q,3):
                a=x[max(0,at-24000):at+24800]
                b=x[max(0,at-24000):at+28000]
                checks+=1
                if confirm(rec,a) and confirm(rec,b):
                    original.append(at//64000)
                    continue
                if not broadband(a):
                    continue
                noisy+=1
                retry+=1
                if confirm(rec,wiener(a)):
                    retry+=1
                    if confirm(rec,wiener(b)):
                        added.append(at//64000)
            marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
            all_hits=len(set(original+added)&marks)
            yield dict(block=key,checks=checks,original=len(set(original)&marks),noisyMiss=noisy,
                       addedCalls=retry,after=all_hits,false=len(original+added)-all_hits,sha=row["inputSha"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    lab=cli.parse_args().lab.resolve()
    if lab.is_relative_to(REPO):
        cli.error("Private Lab required")
    writer=None
    for record in screen(lab):
        if not writer:
            writer=csv.DictWriter(sys.stdout,record,lineterminator="\n")
            writer.writeheader()
        writer.writerow(record)
        sys.stdout.flush()
