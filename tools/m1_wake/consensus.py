"""Package W2 and its frozen teacher in order, sharing no validation inputs."""
import hashlib
from pathlib import Path
import sys
import numpy as np

lab = Path(sys.argv[1]).resolve()
root = lab/"research-wake-v2"
if root.resolve().parent != lab or lab.is_relative_to(Path(__file__).resolve().parents[2]):
    raise ValueError("External Lab required")
w2 = (root/"temporal.f32").read_bytes()
with np.load(lab/"research-wake/temporal.npz", allow_pickle=False) as f:
    w1 = b"".join(f[k].astype("<f4").tobytes() for k in f.files)
if (hashlib.sha256(w1).hexdigest() != "8574e4cbd19284954a8ca79e06cf6ef2affc9023f18c74510585e7a3cc4a77f8"
        or hashlib.sha256(w2).hexdigest() != "42c51899fcf26ace9ad55871933e640cec2be23852caaf156e3ebb6f3e9b5628"
        or w1[:192] != w2[:192]):
    raise ValueError("Unexpected base network or changed normalization")
target = root/"consensus.f32"
if not target.exists():
    with target.open("xb") as out:
        out.write(w2+w1)
if target.read_bytes() != w2+w1:
    raise ValueError("Different consensus weights")
print(hashlib.sha256(w2+w1).hexdigest())
