"""Offline, single-core ASR-only screening with fixed audio. No text in reports."""
from pathlib import Path
import os,sys
HERE=Path(__file__).resolve().parent
TOOLS=HERE.parent
sys.path.extend(map(str,[TOOLS,TOOLS/"m1_data",TOOLS/"m1_wake"]))
from fosd import load as cabin,words,errors,sha,yield_to_emulator
from held_v7 import fosd,fleurs,FLEURS_INPUT,FOSD_INPUT
from evaluate import verify_inputs,batch
from tcar import CHANNEL
import argparse,csv,hashlib,io,math,time,zipfile,json
import numpy as np
import soundfile as sf
import sherpa_onnx as so

LABELS=("mở nhạc","tắt nhạc","dừng nhạc")


def data(lab,split):
    if split in ("screen","more"):
        ids=[1] if split=="screen" else [2,3]
        source=lab/"research-data-v8/tcar.wav"
        if sha(source)!=CHANNEL:
            raise ValueError("Changed TCAR")
        bed,sr=sf.read(source,dtype="float32")
        assert sr==16000
        for n in ids:
            key=f"vkyc/unseen{n}"
            verify_inputs(lab,[key])
            k=0
            for ref,x in batch(lab,key):
                noise=bed[k:k+len(x)]
                if len(noise)!=len(x):
                    raise ValueError("Short background")
                k+=len(x)
                noise=noise*(np.linalg.norm(x)/np.linalg.norm(noise)/np.sqrt(10.))
                y=x+noise
                y=(y/max(1.,float(abs(y).max()))).astype("f")
                tag={"mở nhạc":"play","tắt nhạc":"stop"}.get(" ".join(ref),"other")
                yield "clean",tag,ref,x
                yield "tcar10",tag,ref,y
    if split=="screen":
        for name,get,pin in (("fosd",fosd,FOSD_INPUT),("fleurs",fleurs,FLEURS_INPUT)):
            sig=hashlib.sha256()
            for tag,ref,x in get(lab):
                sig.update(hashlib.sha256((tag+"\t"+ref).encode()).digest())
                sig.update(hashlib.sha256(x.astype("<f4").tobytes()).digest())
                yield name,"read",words(ref),x
            if sig.hexdigest()!=pin:
                raise ValueError("Read speech changed")


def load(lab,variant):
    if variant.startswith("pho-"):
        import pho
        return pho.load(lab,variant[4:])
    if variant in ("vietasr","vietasr-greedy","moonshine"):
        import other
        return other.load(lab,variant)
    if variant.startswith("vosk-"):
        import kaldi
        return kaldi.load(lab,variant)
    if variant in ("R","V8"):
        rec=cabin(lab,"V6" if variant=="V8" else "R")
    elif variant=="vi":
        from screen import recognizer
        rec=recognizer(lab)
    else:
        raise ValueError(variant)
    def transcribe(x):
        stream=rec.create_stream()
        stream.accept_waveform(16000,x)
        rec.decode_stream(stream)
        return stream.result.text
    return transcribe


def run(lab,variant,split):
    if lab.is_relative_to(TOOLS.parent):
        raise ValueError("External lab only")
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    yield_to_emulator()
    inputs=list(data(lab,split))
    if len(inputs)!={"screen":244,"more":384}[split]:
        raise ValueError("Different corpus")
    begin=time.perf_counter()
    decode=load(lab,variant)
    loadms=round((time.perf_counter()-begin)*1000)
    stats={}
    for mode,tag,ref,x in inputs:
        yield_to_emulator()
        samples=np.pad(x,(1600 if len(x)<=32000 else 0,0))
        group=stats.setdefault((mode,tag),[hashlib.sha256(),[],[],[],0,0,0,0,0])
        group[0].update(hashlib.sha256(" ".join(ref).encode()).digest())
        group[0].update(hashlib.sha256(samples.astype("<f4").tobytes()).digest())
        start=time.perf_counter()
        cpu=time.process_time()
        text=decode(samples)
        group[1].append((time.perf_counter()-start)*1000)
        group[2].append((time.process_time()-cpu)*1000)
        hyp=words(text)
        group[3].append(int(hyp==ref))
        group[4]+=len(ref)
        group[5]+=errors(ref,hyp)
        group[6]+=int(not hyp)
        group[7]+=int(hyp!=ref and " ".join(hyp) in LABELS)
        group[8]+=len(x)
    for (mode,tag),(h,wall,cpu,hits,n,e,empty,wrong,length) in stats.items():
        yield dict(variant=variant,split=split,mode=mode,group=tag,cases=len(hits),exact=sum(hits),
                   words=n,errors=e,empty=empty,falseMusic=wrong,samples=length,loadMs=loadms,
                   p95Ms=round(sorted(wall)[math.ceil(.95*len(wall))-1]),cpuMs=round(sum(cpu)),
                   inputSha=h.hexdigest(),exactMask="".join(map(str,hits)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("lab",type=Path)
    p.add_argument("variant")
    p.add_argument("--split",choices=["screen","more"],default="screen")
    args=p.parse_args()
    rows=list(run(args.lab.resolve(),args.variant,args.split))
    w=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
