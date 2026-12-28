"""Build local, temporary ASR batches from Google FLEURS vi_vn (CC BY 4.0)."""
import hashlib
import io
from pathlib import Path
import sys
import tarfile
import urllib.request
import wave
import zipfile

import soundfile as sf

REV = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
URL = f"https://huggingface.co/datasets/google/fleurs/resolve/{REV}/data/vi_vn"
HASHES = {
    "dev": ("c9bc17cede9765b1c75cb7a608f7066cb6bb6f8245cc75d721a5217a5dffb414",
            "8821a394c99069409b3ce7bb5cd14b10b709f2ee2fea16f42b4701e1cc9ef673"),
    "test": ("eb744c2be5f677b49c35527d428a4f647294bd0f67abd790c296e91efaaffb93",
             "b359261216ef14b8eea159abce794e270c2a0be903218cf1e1e8f7c7c1565b5c")
}


def fetch(root, key, digest):
    path = root / Path(key).name
    if not path.exists():
        urllib.request.urlretrieve(f"{URL}/{key}", path)
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {key}")
    return path


def build(root, split, count, excluded):
    tsv, audio = HASHES[split]
    rows = fetch(root, split+".tsv", tsv).read_text(encoding="utf8").splitlines()
    archive = fetch(root, f"audio/{split}.tar.gz", audio)
    selected = {}
    for line in rows:
        key, name, _, ref, _, length, _ = line.split("\t")
        if key not in excluded and 32000 <= int(length) <= 160000:
            selected[name] = (len(selected), ref, int(length))
            excluded.add(key)
        if len(selected) == count:
            break
    if len(selected) != count:
        raise ValueError("Too few eligible prompts")
    seconds = 0
    with tarfile.open(archive, "r|gz") as tar, zipfile.ZipFile(root/f"{split}.zip", "w") as batch:
        for item in tar:
            name = Path(item.name).name
            if name not in selected or not item.isfile():
                continue
            idx, ref, length = selected.pop(name)
            samples, rate = sf.read(io.BytesIO(tar.extractfile(item).read()), dtype="float32")
            if rate != 16000 or samples.ndim != 1 or len(samples) != length:
                raise ValueError("Unexpected recording format")
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav:
                wav.setparams((1, 2, rate, 0, "NONE", ""))
                wav.writeframes((samples.clip(-1, 1)*32767).round().astype("<i2").tobytes())
            batch.writestr(f"{idx}.wav", buf.getvalue())
            batch.writestr(f"{idx}.ref", ref)
            seconds += length/rate
        if selected:
            raise ValueError("Missing clips")
    print(split, count, seconds)


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep voice data outside the repository")
    root.mkdir(parents=True, exist_ok=True)
    seen = set()
    build(root, "dev", 24, seen)
    build(root, "test", 48, seen)
    if (root/"clips").is_dir() and (root/"neural/clips").is_dir():
        from clips import prompts
        with zipfile.ZipFile(root/"commands.zip", "w") as batch:
            for group, folder in enumerate(["clips", "neural/clips"]):
                for i, ref in enumerate(prompts[:7]):
                    idx = i+group*7
                    batch.write(root/folder/f"{i}.wav", f"{idx}.wav")
                    batch.writestr(f"{idx}.ref", ref)
