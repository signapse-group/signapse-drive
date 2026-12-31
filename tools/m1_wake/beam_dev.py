"""Unhinted V6 ASR comparison on the fixed development proposals only."""
from dsp_dev import REPO,broadband,digest,models,np,proposals,recognizer,scores
from rates_dev import stretch
import csv,sys,zipfile,re,unicodedata
from pathlib import Path
from unittest.mock import patch
import sherpa_onnx
import gc
import collections


def build(root,width):
    if not width:
        return recognizer(root)
    create=sherpa_onnx.OfflineRecognizer.from_transducer
    def beam(**kwargs):
        kwargs.update(max_active_paths=width,decoding_method="modified_beam_search")
        return create(**kwargs)
    with patch.object(sherpa_onnx.OfflineRecognizer,"from_transducer",beam):
        return recognizer(root)


def check(rec,y):
    s=rec.create_stream()
    s.accept_waveform(16000,y)
    rec.decode_stream(s)
    words=re.findall(r"[^\W_]+",unicodedata.normalize("NFC",s.result.text.lower()))[:3]
    if words==["trợ","lý","ơi"]:
        return "exact"
    if words==["trợ","lí","ơi"]:
        return "orthographic"
    if words[:2]==["trợ","lý"]:
        return "ending"
    if words[-2:]==["lý","ơi"]:
        return "opening"
    if words[:1]==["trợ"]:
        return "following"
    return "other"


def evaluate(rec,x,events):
    errors=collections.Counter()
    calls=0
    detected=set()
    for at in events:
        a=x[max(0,at-24000):at+24800]
        b=x[max(0,at-24000):at+28000]
        for step in (40,38):
            if step!=40 and not broadband(a):
                continue
            calls+=1
            error=check(rec,a if step==40 else stretch(a,step))
            if error=="exact":
                calls+=1
                error=check(rec,b if step==40 else stretch(b,step))
                if error=="exact":
                    detected.add(at//64000)
                    break
        errors[error]+=1
    return calls,detected,errors


def compare(root):
    student,teacher=models(root)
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
            events=list(proposals(x,p,q,3))
            for width in (0,4):
                rec=build(root,width)
                calls,hits,e=evaluate(rec,x,events)
                del rec
                gc.collect()
                marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
                if not width:
                    base=hits
                yield dict(block=key,width=width,checks=len(events),calls=calls,hits=len(hits&marks),
                           false=e["exact"]-len(hits&marks),gained=len((hits-base)&marks),lost=len((base-hits)&marks),
                           **{k:e[k] for k in ("orthographic","ending","opening","following","other")},inputSha=row["inputSha"])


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
