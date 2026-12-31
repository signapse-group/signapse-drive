"""Two whole-file views on PC, using the same ORT encoder in both arms."""
from screen_v5 import V5, DEV, HELD, batch, verify_inputs, paths, sha, words, support_fn
from v5 import yield_to_emulator
from pathlib import Path
from collections import Counter
import argparse
import csv
import sys
import numpy as np
import sherpa_onnx

ORT = "ab7bad9ce952024afdbf3de89ad72f66a9e52a8a4d979ec001bc1e4e2a051d81"
TARGETS = ("mở nhạc","tắt nhạc")


def decode(lab, model, path, groups):
    engine = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(lab/"r4.ort"), decoder=str(model/"r4-decoder.onnx"),
        joiner=str(path), tokens=str(model/"tokens.txt"), num_threads=1,
        decoding_method="modified_beam_search", max_active_paths=16)
    def once(x, pad):
        yield_to_emulator()
        s=engine.create_stream()
        s.accept_waveform(16000,np.pad(x,(pad,0)))
        engine.decode_stream(s)
        return " ".join(words(s.result.text))
    support = support_fn(lab)
    for name in groups:
        for y,x in batch(lab,name):
            a = once(x,1600 if len(x)<=32000 else 0)
            b = once(x,3200) if a in TARGETS else None
            ok = a==b and support(x)[TARGETS.index(a)]>=.8
            yield name," ".join(y),a,b,ok


def run(lab, pin, held):
    _, model=paths(lab)
    keys=HELD if held else DEV
    verify_inputs(lab,keys)
    old=lab/"research-r4-v5/candidate-v5.onnx"
    new=lab/"research-r4-v6/candidate-v6.onnx"
    if (sha(old)!=V5 or sha(new)!=pin or sha(lab/"r4.ort")!=ORT
            or sherpa_onnx.__version__!="1.13.8"):
        raise ValueError("Unexpected assets or runtime")
    first=list(decode(lab,model,old,keys))
    totals={}
    for prev, row in zip(first,decode(lab,model,new,keys),strict=True):
        name,y,a,b,ok=row
        if prev[:2]!=row[:2]:
            raise ValueError("Changed order")
        group=("play","stop")[TARGETS.index(y)] if y in TARGETS else "other"
        ctr=totals.setdefault((name,group),Counter())
        ctr["cases"]+=1
        for prefix,(_,_,u,v,gate) in (("base",prev),("new",row)):
            ctr[prefix+"Exact"]+=int(u==y)
            ctr[prefix+"Miss"]+=int(u in TARGETS and u!=y)
            ctr[prefix+"Both"]+=int(u==v==y)
            ctr[prefix+"Supported"]+=int(gate and u==y)
            ctr[prefix+"Risk"]+=int(gate and u!=y)
        aok = prev[-1] and prev[2]==y
        bok = ok and a==y
        ctr["gained"]+=int(bok and not aok)
        ctr["lost"]+=int(aok and not bok)
    return [dict(batch=k,group=g,**c,sha=pin) for (k,g),c in sorted(totals.items())]


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("pin")
    cli.add_argument("--held",action="store_true")
    args=cli.parse_args()
    result=run(args.lab.resolve(),args.pin,args.held)
    writer=csv.DictWriter(sys.stdout,result[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)
    if any(r["newRisk"] for r in result):
        sys.exit("Unsafe acoustic support")
