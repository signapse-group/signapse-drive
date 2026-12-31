"""Whole-waveform shadow evidence only. Never writes inference decisions."""
from v5 import yield_to_emulator
from adapt import sha, REPO
from pathlib import Path
import argparse
import sys
import csv
import zipfile
import numpy as np
sys.path.insert(0,str(REPO/"tools/m1_music"))
from study import PRIMARY, ALTERNATE, read_model, scores, features
from compare_music import label
from regression import batches, fixture

def run(lab):
    paths = [lab/"music-veto.f32",lab/"music-veto-bed.f32"]
    if list(map(sha,paths))!=[PRIMARY,ALTERNATE]:
        raise ValueError("Unexpected verifier")
    nets=list(map(read_model,paths))
    for folder in ("research-joint/v5align/cold-ort-BACKGROUND","m15-r-room-rivals","m15-r-room-pause"):
        for name,meta,rows in batches([lab/folder]):
            path=fixture(lab,name)
            if meta["inputSha"].lower()!=sha(path):
                raise ValueError("Unexpected archive")
            counts=dict.fromkeys("tested uncertain otherStrong stable wrong eligible correctHeld".split(),0)
            with zipfile.ZipFile(path) as z:
                for i,row in enumerate(rows):
                    if i%16==0:
                        yield_to_emulator()
                    x=np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype(float)/32768
                    floor=int(row["elevatedFloor"]=="true")
                    a,b=nets[floor],nets[1-floor]
                    f=features(x)[None]
                    p,q=scores(f,a)[0],scores(f,b)[0]
                    counts["tested"]+=1
                    for j in range(2):
                        if not .2<=p[j]<.8:
                            continue
                        counts["uncertain"]+=1
                        if q[j]<.995:
                            continue
                        counts["otherStrong"]+=1
                        if not all(scores(features(np.pad(x,(pad,0)))[None],a)[0,j]>=.8 for pad in (40,80,120)):
                            continue
                        counts["stable"]+=1
                        expected=label(z.read(f"{i}.ref"))
                        counts["wrong"]+=int(expected!=j)
                        if row["acousticVeto"]=="true" and row["outcome"]=="CONFIRM":
                            counts["eligible"]+=1
                            counts["correctHeld"]+=int(expected==j and int(row["errors"])==0)
            yield dict(batch=name,**counts,inputSha=meta["inputSha"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    rows=list(run(cli.parse_args().lab.resolve()))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["wrong"] for r in rows) or not any(r["correctHeld"] for r in rows):
        sys.exit("No safe gain")
