"""Fetch the public-domain car-start recording from Wikimedia, never music.

Run in PowerShell 7 with the Lab interpreter:
    & $py tools/m1_data/car_start.py $lab
The source remains an unmodified Ogg Vorbis recording alongside its credit.
"""
from pathlib import Path
import argparse
import hashlib
import urllib.request

REPO = Path(__file__).resolve().parents[2]
URL = "https://upload.wikimedia.org/wikipedia/commons/e/eb/Starting_a_car_and_driving.ogg"
SOURCE = "https://commons.wikimedia.org/wiki/File:Starting_a_car_and_driving.ogg"
SIZE = 1269848
# Original Wikimedia Commons imageinfo for page 23994499, uploaded 2013-01-19.
SHA1 = "68fbf4f697ef7f846e9ace5acd183645328bedcb"


def fetch(lab):
    root = lab.resolve()
    folder = (root/"research-data-v8").resolve()
    if root.is_relative_to(REPO) or folder.parent != root:
        raise ValueError("Use a private external Lab")
    folder.mkdir(exist_ok=True)
    output = folder/"car-start.ogg"
    credit = folder/"CAR-START-CREDIT.txt"
    if output.is_symlink() or credit.is_symlink():
        raise ValueError("Regular files only")
    if output.exists():
        if output.stat().st_size != SIZE:
            raise ValueError("Unexpected recording size")
        data = output.read_bytes()
    else:
        req = urllib.request.Request(URL, headers={"User-Agent":"SignapseDriveLab/1.0 (audio research)"})
        with urllib.request.urlopen(req,timeout=45) as src:
            data = src.read(SIZE+1)
    if len(data)!=SIZE or data[:4]!=b"OggS" or hashlib.sha1(data).hexdigest()!=SHA1:
        raise ValueError("Not the published recording")
    digest = hashlib.sha256(data).hexdigest()
    text = ("Starting a car and driving — stephan, PDSounds #194, 26 April 2007.\n"
            "Worldwide public-domain dedication by the author, with permission for all uses "
            "where dedication is unavailable. Commercial reuse included.\n"
            "Unmodified Wikimedia Commons Ogg Vorbis copy, uploaded by Fæ on 19 January 2013.\n"
            "Car interior: belt, keys, ignition, gears, reversing, moving, indicator. "
            "This is not a Vietnamese in-car command dataset.\n"
            f"{SOURCE}\n{URL}\nSHA-1 (Commons): {SHA1}\nSHA-256: {digest}\n")
    if not credit.exists():
        with credit.open("x", encoding="utf8") as f:
            f.write(text)
    if credit.read_text(encoding="utf8") != text:
        raise ValueError("Existing source record differs")
    if not output.exists():
        with output.open("xb") as f:
            f.write(data)
    print(output.name, SIZE, digest)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("lab",type=Path)
    fetch(parser.parse_args().lab)
