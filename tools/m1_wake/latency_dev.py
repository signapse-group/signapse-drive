"""Estimate emission latency on only the original VN-SLU wake training speakers."""
import csv
import re
import sys
import unicodedata
from pathlib import Path
import zipfile
from worker_priority import configure
configure()
import numpy as np
from fit import PIN,order,parse
from screen import recognizer,digest


def observe(lab):
    rec=recognizer(lab)
    for n,pin in enumerate(PIN,1):
        path=lab/f"vnslu/calls{n}.zip"
        if digest(path)!=pin:
            raise ValueError("Training only")
        batch=lab/f"m15-r-humanwake/vnslu-calls{n}-vi-r4-opt-PREFIX-1-01.txt"
        cases=parse(batch)[-1]
        with zipfile.ZipFile(path) as z:
            for duration in (1550,1750):
                times=[]
                for i,(tag,r) in enumerate(zip(order(n),cases,strict=True)):
                    if tag!="call":
                        continue
                    x=np.frombuffer(z.read(f"{i+2}.wav")[44:],"<i2").astype("f")/32768
                    start=int(r["speechStart"])
                    if not 0<=start<len(x):
                        raise ValueError("No onset")
                    a=np.pad(x,(24000,28000))[start:start+24000+duration*16]
                    s=rec.create_stream()
                    s.accept_waveform(16000,a)
                    rec.decode_stream(s)
                    words=re.findall(r"[^\W_]+",unicodedata.normalize("NFC",s.result.text.lower()))
                    if words[:3]==["trợ","lý","ơi"] and len(s.result.timestamps):
                        index=next(i for i,t in enumerate(s.result.tokens) if any(c.isalpha() for c in t))
                        times.append(round(1000*s.result.timestamps[index])-1500)
                yield dict(split=n,ms=duration,observed=len(times),min=min(times),
                           p50=int(np.median(times)),p95=int(np.percentile(times,95)),max=max(times),inputSha=pin)


if __name__=="__main__":
    rows=list(observe(Path(sys.argv[1])))
    out=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
