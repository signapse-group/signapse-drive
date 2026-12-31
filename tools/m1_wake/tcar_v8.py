"""Hold out the V7 wake streams mixed with one licensed DEMAND TCAR channel."""
from pathlib import Path
import csv
import ctypes
import hashlib
import io
import sys
import wave
import zipfile
import numpy as np

REPO=Path(__file__).resolve().parents[2]
TCAR="ffe4cac12ed78705a52fce5d14f17a4ee838c6f5922446fc66258841323d4a59"
START="26af436299d50ece89864ab192f12ba55ed01ad62e50e4d1c28a82dc966ac044"
VI="sherpa-onnx-zipformer-vi-int8-2025-04-20"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def write(path,data):
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as out:
            out.write(data)
    if digest(path)!=hashlib.sha256(data).hexdigest():
        raise ValueError("Unexpected previous file")


def mix(raw,noise,db):
    # One gain per entire 640s stream, independent of slot labels. Avoid clipping.
    x=np.frombuffer(raw,dtype="<i2").astype(np.float32)
    if len(x)!=640*16000:
        raise ValueError("Changed duration")
    bed=np.resize(noise,len(x))
    bed*=np.linalg.norm(x)/(np.linalg.norm(bed)*10**(db/20))
    y=x+bed
    y*=min(1,32766/np.max(np.abs(y)))
    return np.rint(y).astype("<i2").tobytes()


def ignition(source):
    # The Commons file multiplexes an Ogg Skeleton and one Vorbis stream.
    # Preserve complete Vorbis pages (including their original checksums).
    import soundfile as sf
    data=source.read_bytes()
    i=0
    pages={}
    while i<len(data):
        if data[i:i+4]!=b"OggS":
            raise ValueError("Ogg header")
        start=i+27+data[i+26]
        end=start+sum(data[i+27:start])
        pages.setdefault(data[i+14:i+18],[]).append(data[i:end])
        i=end
    audio,=[stream for stream in pages.values() if b"\x01vorbis" in stream[0]]
    x,rate=sf.read(io.BytesIO(b"".join(audio)),dtype="float32")
    if rate!=44100 or x.shape[1]!=2 or not 44.85<len(x)/rate<44.86:
        raise ValueError("Unexpected recording")
    cutoff=2*7200/rate
    kernel=np.hanning(161)*np.sinc(cutoff*np.arange(-80,81))
    filtered=np.convolve(x.mean(axis=1),kernel/kernel.sum(),"same")
    return np.interp(np.arange(len(x)*16000//rate)*rate/16000,np.arange(len(x)),filtered).astype("f")


def prepare(lab,car="tcar"):
    folder=(lab/"research-data-v8").resolve()
    filename,pin={"tcar":("tcar.wav",TCAR),"start":("car-start.ogg",START)}[car]
    source=folder/filename
    if lab.is_relative_to(REPO) or folder.parent!=lab or digest(source)!=pin:
        raise ValueError("Use a private lab with DEMAND TCAR channel one")
    if car=="start":
        track=ignition(source)
    else:
        with wave.open(str(source)) as w:
            if w.getparams()[:4]!=(1,2,16000,4800064):
                raise ValueError("Changed DEMAND audio")
            track=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)
    with (REPO/"emulator/M1-stream-r-human.csv").open(encoding="utf-8-sig") as f:
        pins={r["block"]:r["inputSha"].lower() for r in csv.DictReader(f)}
    for db in (10,0):
        dst=folder/f"{car}-{db}"
        for file in ("silero.onnx","prefix/wake-prefix.f32",VI+"/tokens.txt",
                     VI+"/decoder-epoch-12-avg-8.onnx",VI+"/joiner-epoch-12-avg-8.int8.onnx"):
            write(dst/file,(lab/file).read_bytes())
        for key in ("human","humanother"):
            src=lab/"stream"/(key+".zip")
            if digest(src)!=pins[key]:
                raise ValueError("Changed input")
            buf=io.BytesIO()
            with zipfile.ZipFile(src) as original,zipfile.ZipFile(buf,"w") as out:
                for name in original.namelist():
                    data=original.read(name)
                    if name=="audio.pcm":
                        data=mix(data,track,db)
                    entry=zipfile.ZipInfo(name)
                    entry.create_system=0
                    out.writestr(entry,data)
            target=dst/"stream"/src.name
            write(target,buf.getvalue())
            yield dict(block=key,snr=db,original=pins[key],noise=pin,inputSha=digest(target))


if __name__=="__main__":
    if not ctypes.WinDLL("kernel32").SetPriorityClass(ctypes.c_void_p(-1),0x40):
        raise OSError("Priority")
    rows=list(prepare(Path(sys.argv[1]).resolve(),*sys.argv[2:]))
    w=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
