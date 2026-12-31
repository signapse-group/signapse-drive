"""Fetch only pinned inference assets, outside the source tree. No model code is executed."""
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request

REV = "b4b52eb920c25612b190740fb9eb1a812f32df79"
URL = f"https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/resolve/{REV}/package"
STREAM_REV = "3ce49550c9c4a90c6823e3d54e73b86f6cb29e47"
STREAM_URL = f"https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-streaming-r1/resolve/{STREAM_REV}"
REMOTE = {
    "r4-encoder.onnx": "encoder-epoch-12-avg-8.int8.onnx",
    "r4-decoder.onnx": "decoder-epoch-12-avg-8.onnx",
    "r4-joiner.onnx": "joiner-epoch-12-avg-8.int8.onnx",
    "tokens.txt": "tokens.txt",
}
STREAM_FILES = {
    "c16-encoder.onnx": "package-c16/encoder.int8.onnx",
    "c32-encoder.onnx": "package-c32/encoder.int8.onnx",
    "r1-decoder.onnx": "package-c16/decoder.onnx",
    "r1-joiner.onnx": "package-c16/joiner.int8.onnx",
    "tokens.txt": "package-c16/tokens.txt",
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def prepare(root, streaming=False):
    repo = Path(__file__).resolve().parents[1]
    version, url, files = ("r1", STREAM_URL, STREAM_FILES) if streaming else ("r4", URL, REMOTE)
    dest = (root / f"cabin-{version}").resolve()
    if dest.is_relative_to(repo):
        raise ValueError("Use a separate lab directory")
    dest.mkdir(parents=True, exist_ok=True)
    pins = (repo / f"app/src/main/assets/{version}.sha256").read_text().splitlines()
    if len(pins) != len(files) or {line.split("  ")[1] for line in pins} != set(files):
        raise ValueError("Incomplete asset manifest")
    for line in pins:
        digest, name = line.split("  ")
        remote = files[name]
        path = dest / name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=dest) as tmp:
                item = Path(tmp) / name
                with urllib.request.urlopen(f"{url}/{remote}", timeout=90) as response, item.open("xb") as f:
                    shutil.copyfileobj(response, f)
                if sha(item) != digest:
                    raise ValueError(f"Bad download: {name}")
                item.replace(path)
        if sha(path) != digest:
            raise ValueError(f"Unexpected local file: {name}")
        print(name, path.stat().st_size)


if __name__ == "__main__":
    if sys.argv[2:] not in ([], ["--streaming"]):
        raise ValueError("Expected LAB [--streaming]")
    prepare(Path(sys.argv[1]).resolve(), "--streaming" in sys.argv[2:])
