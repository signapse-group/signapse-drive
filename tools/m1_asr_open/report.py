"""Build a paired ASR report. Keep masks, audio and transcripts out of Git."""
import argparse
import csv
from pathlib import Path
import sys

KEYS={"screen":244,"more":384}


def read(path,variant,split):
    with path.open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    data={}
    for r in rows:
        key=r["mode"],r["group"]
        mask=r["exactMask"]
        if (key in data or r["variant"]!=variant or r["split"]!=split
                or set(mask)-set("01") or len(mask)!=int(r["cases"]) or mask.count("1")!=int(r["exact"])):
            raise ValueError("Inconsistent data: "+path.name)
        data[key]=r
    if sum(int(r["cases"]) for r in rows)!=KEYS[split]:
        raise ValueError("Incomplete run: "+path.name)
    return data


def compare(directory,variants,split):
    baseline=read(directory/"V8.csv","V8",split)
    if len(variants)!=len(set(variants)) or "V8" not in variants:
        raise ValueError("One row per decoder required")
    for variant in variants:
        rows=read(directory/(variant+".csv"),variant,split)
        if rows.keys()!=baseline.keys():
            raise ValueError("Group mismatch")
        for k,r in rows.items():
            previous=baseline[k]
            if any(r[field]!=previous[field] for field in ("inputSha","cases","words","samples")):
                raise ValueError("Audio or label mismatch")
            pairs=list(zip(previous["exactMask"],r["exactMask"],strict=True))
            yield {**{col:v for col,v in r.items() if col!="exactMask"},
                   "werPct":round(100*int(r["errors"])/int(r["words"]),2),
                   "cpuRTF":round(int(r["cpuMs"])*16/int(r["samples"]),3),
                   "gainedVsV8":pairs.count(("0","1")),"lostVsV8":pairs.count(("1","0"))}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("variants",nargs="+")
    p.add_argument("--split",choices=KEYS,default="screen")
    args=p.parse_args()
    rows=list(compare(args.directory,args.variants,args.split))
    w=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
