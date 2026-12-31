"""PC-only M1-B study. Never writes to Drive, its staged files or existing model paths."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
if os.name == "nt" and __name__ == "__main__":
    import ctypes
    dll = ctypes.WinDLL("kernel32")
    handle = ctypes.c_void_p(-1)
    cpu = int(os.environ.get("M1_MUSIC_CPU", "0"))
    if not 0 <= cpu < min(os.cpu_count() or 1,64):
        raise ValueError("Choose an available CPU index")
    if not dll.SetPriorityClass(handle, 0x40) or not dll.SetProcessAffinityMask(handle, ctypes.c_size_t(1 << cpu)):
        raise OSError("Cannot guarantee isolated single-core training")

import numpy as np

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from music_verifier import dev_recordings, features, train, scores, WORDS, RIVALS
from pipeline_samples import instrumental
from vkyc import FILES

BED = "c6ee566c9979094658a2c44d4ff11f5cd9c976c0fdf76dcdc5e90eeaf42704f3"
PRIMARY = "cd500f30d9afdbff35123aa4adc9520d73760107fdb16c32176088e9709e89b2"
ALTERNATE = "78f72b6946b48f2466e749a66a495144b851aa9b34e4938037612c7e27c091c2"
SEED = 330517
THRESHOLD = .995


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def acoustic(x):
    """24 contiguous bands at 50 Hz/bin. Normalize steady noise independently per band."""
    if not 320 <= len(x) <= 192000 or not np.isfinite(x).all() or np.max(abs(x)) < 1e-5:
        raise ValueError("Invalid PCM")
    frames = np.lib.stride_tricks.sliding_window_view(x, 320)[::160]
    fft = np.fft.rfft(frames * np.hanning(320))
    power = (np.abs(fft[:, 3:99])**2).reshape(len(frames), 24, 4).sum(2)
    k = len(frames)//5
    floor = np.partition(power, k, axis=0)[k]
    bands = np.log1p(power / (floor + 1e-4*power.max() + 1e-12))
    level = np.linalg.norm(bands, axis=1)
    bands /= np.maximum(level[:, None], 1.)
    activity = np.maximum(0., level - np.quantile(level, .2))
    activity /= max(1e-8, activity.max())
    # Choose the strongest half-second as an anchor, but let both sides extend.
    smooth = np.convolve(activity, np.ones(min(49,len(activity))), mode="same")
    mid = smooth.argmax()
    strong = np.flatnonzero((activity >= .23) & (abs(np.arange(len(level))-mid) < 62))
    a, b = (max(0, strong[0]-3), min(len(level)-1, strong[-1]+3)) if len(strong) else (0,len(level)-1)
    idx = np.r_[np.linspace(a,b,32).round().astype(int), np.maximum(a,b-np.arange(15,-1,-1)*2)]
    return np.column_stack((bands[idx], activity[idx])).astype("f").ravel()


def augment(x, bed, rng):
    yield x
    for db in (5, 7.5, 10, 12.5, 15, None):
        speed = rng.uniform(.94, 1.06)
        raw = np.interp(np.arange(0,len(x),speed), np.arange(len(x)), x)
        raw = np.pad(raw, rng.integers(0, 2200, 2))
        if db is None:
            bg = rng.standard_normal(len(raw))
            db = rng.uniform(7,20)
        else:
            pos = rng.integers(len(bed)) + np.arange(len(raw))*rng.uniform(.85,1.16)
            index = pos.astype(int)
            fraction = pos-index
            bg = bed[index%len(bed)]*(1-fraction) + bed[(index+1)%len(bed)]*fraction
            bg[1:] -= rng.uniform(-.35,.83)*bg[:-1]
            bg += rng.standard_normal(len(raw))*np.std(bg)*rng.uniform(0,.25)
        mix = raw + bg * np.linalg.norm(raw)/max(1e-8, np.linalg.norm(bg))*10**(-db/20)
        yield mix / max(1.,np.max(abs(mix)))


def synthetic(root, rng):
    # Same phrase inventory as the Lab. Explicit ORT caps avoid spin waits
    # between the synthesizer's worker threads on a single logical CPU.
    import onnxruntime as ort
    from piper_tts import PiperVoice, SynthesisConfig
    from piper_tts.config import PiperConfig
    path = root/"vi_VN-vais1000-medium.onnx"
    cfg = json.loads(path.with_suffix(".onnx.json").read_text(encoding="utf8"))
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    voice = PiperVoice(session=session, config=PiperConfig.from_dict(cfg), download_dir=root)
    for label, phrase in enumerate(WORDS + RIVALS):
        for _ in range(100 if label < 2 else 18):
            opts = SynthesisConfig(length_scale=float(rng.uniform(.76, 1.45)))
            raw = b"".join(c.audio_int16_bytes for c in voice.synthesize(phrase,opts))
            x = np.frombuffer(raw,"<i2").astype(float)/32768
            yield min(label,2), np.interp(np.arange(0,len(x),voice.config.sample_rate/16000),
                                          np.arange(len(x)), x)


def fit(root, output):
    if any(not (root/"vkyc"/(key+".zip")).is_file() for key in FILES):
        raise ValueError("Missing local VKYC recordings")
    source, = root.glob("music-36s-*.wav")
    if sha(source) != BED:
        raise ValueError("Training audio must differ from both evaluation tracks")
    bed = instrumental(source)
    rng = np.random.default_rng(SEED)
    x, y = [], []
    for name, rows in (("VKYC",dev_recordings(root/"vkyc")), ("Piper", synthetic(root,np.random.default_rng(SEED+1)))):
        counts = [0,0,0]
        for i,(label,raw) in enumerate(rows):
            if i and i%100==0:
                print(name, i, "recordings augmented", flush=True)
            # A separate synthetic voice is not evidence of performance on new speakers.
            counts[label] += 1
            for signal in augment(raw,bed,rng):
                x.append(acoustic(signal))
                y.append(label)
        print(name, counts, flush=True)
    print("Training",len(y),flush=True)
    params = train(np.asarray(x), np.asarray(y))
    data = b"".join(t.astype("<f4").tobytes() for t in params)
    if len(data)!=240780 or not np.isfinite(np.frombuffer(data,"<f4")).all():
        raise ValueError("Invalid weights")
    with output.open("xb") as f:
        f.write(data)
    print("Candidate",sha(output))


def read_model(path):
    data = np.fromfile(path,dtype="<f4")
    if len(data)!=60195 or not np.isfinite(data).all():
        raise ValueError("Wrong acoustic model")
    shapes = [(1200,), (1200,), (1200,48), (48,), (48,3), (3,)]
    params = []
    for shape in shapes:
        n = int(np.prod(shape))
        params.append(data[:n].reshape(shape))
        data = data[n:]
    return params


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("mode",choices=["fit","evaluate"])
    args = cli.parse_args()
    lab = args.lab.resolve()
    dst = (lab/"research-music").resolve()
    if lab.is_relative_to(TOOLS.parent) or dst.parent != lab:
        cli.error("Use a private external lab")
    dst.mkdir(exist_ok=True)
    candidate = dst/"bands-v1.f32"
    if args.mode=="fit":
        if candidate.exists():
            cli.error("Keep existing model intact")
        fit(lab, candidate)
    else:
        from compare_music import run
        run(lab, candidate)
