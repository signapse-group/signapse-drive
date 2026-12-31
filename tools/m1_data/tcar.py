"""Fetch one DEMAND in-car background channel, never the other environments."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request
import wave
import zipfile

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO/"tools"/"m1_wake"))
from worker_priority import configure

API = "https://zenodo.org/api/records/1227121"
DOI = "10.5281/zenodo.1227121"
NAME = "TCAR_16k.zip"
SIZE = 130045975
MD5 = "4d930012796bd298932245a26189f973"
ARCHIVE = "6b48e45f273ea8d401b5ec97d22c864169684b0ad231bef4a1758922aa5daedc"
CHANNEL = "ffe4cac12ed78705a52fce5d14f17a4ee838c6f5922446fc66258841323d4a59"


def digest(path, method="sha256"):
    with path.open("rb") as f:
        return hashlib.file_digest(f, method).hexdigest()


def get_archive(folder):
    path = folder/NAME
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            stage = Path(tmp)/NAME
            with urllib.request.urlopen(f"{API}/files/{NAME}/content",timeout=240) as stream, stage.open("xb") as out:
                remaining = SIZE
                while remaining:
                    buf = stream.read(min(remaining, 65536))
                    if not buf:
                        raise IOError("Incomplete archive")
                    out.write(buf)
                    remaining -= len(buf)
                if stream.read(1):
                    raise IOError("Unexpected archive length")
            if digest(stage,"md5") != MD5:
                raise ValueError("Zenodo archive digest mismatch")
            with path.open("xb") as out, stage.open("rb") as src:
                shutil.copyfileobj(src,out,length=65536)
    if path.stat().st_size != SIZE or digest(path,"md5") != MD5 or digest(path) != ARCHIVE:
        raise ValueError("Changed archive")
    return path


def main(root):
    if root.is_relative_to(REPO):
        raise ValueError("External Lab required")
    folder = (root/"research-data-v8").resolve()
    if folder.parent != root:
        raise ValueError("Use the private Lab directory")
    folder.mkdir(exist_ok=True)
    with urllib.request.urlopen(API,timeout=30) as r:
        rec = json.load(r)
    files = [f for f in rec["files"] if f["key"] == NAME]
    if (rec["doi"] != DOI or rec["metadata"]["license"]["id"] != "cc-by-4.0"
            or len(files) != 1 or files[0]["checksum"] != "md5:"+MD5 or files[0]["size"] != SIZE):
        raise ValueError("Changed Zenodo record")
    notice = ("Thiemann, J., Ito, N. and Vincent, E. (2013). "+rec["metadata"]["title"]+
              f". Zenodo. https://doi.org/{DOI}\nCC BY 4.0 https://creativecommons.org/licenses/by/4.0/\n"
              "TCAR 16 kHz, one channel extracted without audio modification. "
              "Use as an acoustic background, not a Vietnamese speech recording.\n")
    credit = folder/"DEMAND-CREDIT.txt"
    if not credit.exists():
        with credit.open("x",encoding="utf-8") as f:
            f.write(notice)
    if credit.read_text(encoding="utf-8") != notice:
        raise ValueError("Different attribution")
    path = get_archive(folder)
    print("Archive SHA-256", digest(path))
    with zipfile.ZipFile(path) as z:
        members = [n for n in z.namelist() if n.lower().endswith(".wav")]
        if len(members) != 16 or any(not n.startswith("TCAR/") for n in members):
            raise ValueError("Unexpected TCAR channel list")
        name = sorted(members)[0]
        info = z.getinfo(name)
        print(name,info.file_size)
        if name != "TCAR/ch01.wav" or info.file_size != 9600172:
            raise ValueError("Unexpected channel size")
        dest = folder/"tcar.wav"
        if not dest.exists():
            with z.open(info) as src, dest.open("xb") as out:
                shutil.copyfileobj(src,out,length=65536)
        if dest.stat().st_size!=info.file_size or digest(dest) != CHANNEL:
            raise ValueError("Unexpected channel content")
    with wave.open(str(dest),"rb") as f:
        if f.getparams()[:5] != (1,2,16000,4800064,"NONE"):
            raise ValueError("Unexpected TCAR PCM format")
        print("Channel SHA-256", digest(dest), f.getparams())


if __name__=="__main__":
    configure()
    if os.name=="nt":
        import ctypes
        if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),4):
            raise OSError("Cannot restrict CPU affinity")
    parser=argparse.ArgumentParser()
    parser.add_argument("lab",type=Path)
    main(parser.parse_args().lab.resolve())
