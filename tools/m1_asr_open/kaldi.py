"""Vosk Vietnamese 0.4, explicit local model only, no constrained grammar."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import numpy as np

PINS={"vosk-small":("vosk-model-small-vn-0.4","efe5c8494212110471a79befc48c79da679e5b1fc52a4ffb500222ff86d622e5"),
      "vosk-full":("vosk-model-vn-0.4","a8ce6ee52e369b8f23f56e87e037db10322e6d94779b08d5e1ab21cb4b737380")}


def load(lab,variant):
    base=lab/"research-asr-open/vosk"
    name,pin=PINS[variant]
    source=base/(name+".zip")
    with source.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=pin:
            raise ValueError("Vosk archive mismatch")
    with zipfile.ZipFile(source) as z:
        for item in z.infolist():
            path=base/item.filename
            if path.resolve()!=path or not path.is_relative_to(base/name):
                raise ValueError("Invalid Vosk entry")
            if item.is_dir():
                continue
            raw=z.read(item)
            if not path.exists():
                path.parent.mkdir(exist_ok=True,parents=True)
                with path.open("xb") as out:
                    out.write(raw)
            if path.read_bytes()!=raw:
                raise ValueError("Existing Vosk files changed")
    sys.path.insert(0,str(base/"deps"))
    import vosk
    vosk.SetLogLevel(-1)
    model=vosk.Model(str(base/name))
    def decode(x):
        rec=vosk.KaldiRecognizer(model,16000)
        raw=np.rint(np.clip(x,-1,1)*32767).astype("<i2").tobytes()
        pieces=[]
        for i in range(0,len(raw),8000):
            if rec.AcceptWaveform(raw[i:i+8000]):
                pieces.append(json.loads(rec.Result())["text"])
        pieces.append(json.loads(rec.FinalResult())["text"])
        return " ".join(pieces)
    return decode
