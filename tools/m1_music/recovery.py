"""Diagnose lost decisions without storing ASR text.

Run recovery.py LAB v4c v5 and recovery.py LAB v6 --extra. The acoustic
columns are the two R verifier scores for the PLAY class only. They are
provided for the short music case and have no meaning for navigation.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"m1_r4"))
from screen_v5 import V5,V4C,yield_to_emulator,sha,verify_inputs,words,np,sherpa_onnx
from adapt import paths
from disputes import BLOCK,RIVAL,TARGETS,evidence
from regression import batches,fixture
import csv
import zipfile

ORT="ab7bad9ce952024afdbf3de89ad72f66a9e52a8a4d979ec001bc1e4e2a051d81"
V6="897ee6432fe6118f3ed4aaebb51a455701540829939e38ccce5a8a7ed5947216"
def engine(lab,variant):
    yield_to_emulator()
    _,m=paths(lab)
    encoder=lab/"r4.ort"
    j=lab/f"research-r4-{variant[:2]}"/f"candidate-{variant}.onnx"
    if sha(encoder)!=ORT or sha(j)!={"v4c":V4C,"v5":V5,"v6":V6}[variant] or sherpa_onnx.__version__!="1.13.8":
        raise ValueError("Unexpected model")
    rec=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=str(encoder), decoder=str(m/"r4-decoder.onnx"),
        joiner=str(j), tokens=str(m/"tokens.txt"), num_threads=1,decoding_method="modified_beam_search",max_active_paths=16)
    def decode(x,pad):
        yield_to_emulator()
        s=rec.create_stream()
        s.accept_waveform(16000,np.pad(x,(pad*16,0)))
        rec.decode_stream(s)
        return words(s.result.text)
    return decode

def losses(lab):
    base=lab/"research-joint"
    old={k:(i,r) for k,i,r in batches([base/"v4cdual"/f"results-{V4C}-BACKGROUND"])}
    for name,info,cases in batches([base/"v5align/cold-ort-BACKGROUND"]):
        before,prev=old[name]
        if before["inputSha"]!=info["inputSha"] or info["annotations"]!=before["annotations"]:
            raise ValueError("Different input")
        if info["model"]!="vi-r4-ort" or info["apk"].lower()!="f5005cc80f18767a9f87e94cad39664a898b42506fbbe05637b48b448f466cee":
            raise ValueError("Unexpected candidate")
        for i,(r,t) in enumerate(zip(prev,cases,strict=True)):
            if r["correct"] and not t["correct"]:
                path=fixture(lab,name)
                if sha(path)!=info["inputSha"].lower():
                    raise ValueError("Changed recording")
                with zipfile.ZipFile(path) as z:
                    yield name,t,np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype("f")/32768,words(z.read(f"{i}.ref").decode("utf-8-sig"))

def diagnostic(lab,models=("v4c","v5","v6"),extra=False):
    support=evidence(lab)
    data=list(losses(lab))
    for model in models:
        decode=engine(lab,model)
        for name,row,x,ref in data:
            for pad in ((100,200,40,520,840) if extra else (100,200,40)):
                tokens=decode(x,pad)
                yield dict(model=model,fixture=name,pad=pad,size=len(tokens),exact=int(tokens==ref),
                           mismatch=" ".join(str(j) for j,(a,b) in enumerate(zip(tokens,ref)) if a!=b),
                           block=int(bool(set(tokens)&BLOCK)),rival=int(bool(set(tokens)&RIVAL)),
                           onsetMatch=int(all(a[:1]==b[:1] for a,b in zip(tokens,ref))),
                           firstToken=int(tokens[:1]==ref[:1]), finalToken=int(tokens[-1:]==ref[-1:]),
                           music=int(tokens in TARGETS),
                           acoustic=" ".join(f"{v:.3f}" for v in support(x,0,row["elevatedFloor"]=="true")))
            tokens=decode(np.tile(x,2),200)
            yield dict(model=model,fixture=name,pad="repeat",size=len(tokens),exact=int(tokens==ref+ref))
        del decode

if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("variants",nargs="+",choices=["v4c","v5","v6"])
    cli.add_argument("--extra",action="store_true")
    args=cli.parse_args()
    rows=list(diagnostic(args.lab,args.variants,args.extra))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)

