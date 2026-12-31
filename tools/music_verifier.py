"""Local acoustic veto experiment. No intent inference, speaker IDs or audio in the output."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import sys
import zipfile

import numpy as np
import soundfile as sf

from vkyc import FILES, collect

SEED = 330412
DIM = 48 * 25
HIDDEN = 48
WORDS = tuple((Path(__file__).resolve().parents[1] / "intent/bridge/resources/music-verifier.classes")
              .read_text(encoding="utf8").splitlines())
RIVALS = ("mở nhà", "mở nhạt", "mở nhắc", "mở nhật", "mở nhãn", "mở nạp", "tắt nhà",
          "tắt nhạt", "tắc nhạc", "tác nhạc", "thích nhạc", "tải nhạc", "tìm nhạc",
          "dùng nhạc", "đừng mở nhạc", "không mở nhạc", "đừng tắt nhạc", "không tắt nhạc")


def features(x):
    # Same Hann window and 24 bins as SpectrumFrame. Normalize loudness before measuring.
    if not 320 <= len(x) <= 192000 or np.max(np.abs(x)) < 1e-5:
        return np.zeros(DIM, np.float32)
    x = x.astype(np.float64) * (.6 / np.max(np.abs(x)))
    frames = np.lib.stride_tricks.sliding_window_view(x, 320)[::160]
    rms = np.sqrt(np.mean(frames * frames, axis=1))
    rms /= max(rms.max(), 1e-9)
    threshold = np.clip(np.sort(rms)[len(rms)//10]*2.5, .12, .3)
    active = np.flatnonzero(rms >= threshold)
    if not len(active):
        return np.zeros(DIM, np.float32)
    a, b = max(0, active[0]-3), min(len(rms)-1, active[-1]+3)
    idx = np.r_[a + (np.arange(32)*(b-a)+15)//31, np.maximum(a, b-np.arange(15, -1, -1)*2)]
    spectrum = np.log1p(np.abs(np.fft.rfft(frames[idx]*np.hanning(320))[:, 4:76:3])**2)
    norm = np.linalg.norm(spectrum, axis=1)
    spectrum[norm < .1] = 0
    spectrum /= np.maximum(norm[:, None], .1)
    return np.column_stack((spectrum, rms[idx])).astype(np.float32).ravel()


def dev_recordings(root):
    # Keep test1-3, off1-2 and the final paired set entirely out of training.
    # The 16 dev speakers contribute other utterances, never their Lab examples.
    first = {k: collect(root, k, v[1]) for k, v in FILES.items()}
    shared = set.intersection(*(set(c) for c in first.values()))
    ordered = sorted(shared, key=lambda s: hashlib.sha256(s.encode()).digest())
    dev = set(ordered[:16])
    protected = set(ordered[16:176])
    available = set.union(*(set(c) for c in first.values())) - protected
    if len(protected) != 160:
        raise ValueError("Incomplete speaker split")
    print("Training speakers", len(available), "including", len(dev), "dev. Excluded", len(protected))
    for label, key in enumerate(FILES):
        with zipfile.ZipFile(root / f"{key}.zip") as z:
            for name in sorted(z.namelist()):
                match = re.fullmatch(rf"{key}/([0-9]{{3}})_[0-9a-f]{{24}}\.wav", name)
                if not match or match[1] not in available:
                    continue
                raw, rate = sf.read(io.BytesIO(z.read(name)), dtype="int16")
                if (rate != 16000 or raw.ndim != 1 or not 320 <= len(raw) <= 192000 or
                        (match[1] in dev and raw.astype("<i2").tobytes() == first[key][match[1]][44:])):
                    continue
                yield min(label, 2), raw.astype(float)/32768


def synthetic(root, rng):
    from piper_tts import PiperVoice, SynthesisConfig
    voice = PiperVoice.load(str(root / "vi_VN-vais1000-medium.onnx"))
    for label, phrase in enumerate(WORDS + RIVALS):
        for _ in range(100 if label < 2 else 18):
            opts = SynthesisConfig(length_scale=float(rng.uniform(.76, 1.45)))
            raw = b"".join(c.audio_int16_bytes for c in voice.synthesize(phrase, opts))
            data = np.frombuffer(raw, "<i2").astype(float)/32768
            yield min(label, 2), np.interp(np.arange(0, len(data), voice.config.sample_rate/16000),
                                           np.arange(len(data)), data)


def mixes(wav, bed, rng):
    """Vary arrangement, level and playback rate without using any held-out audio."""
    for db in (-2, 1, 4, 7, 10, 15):
        speed = rng.uniform(.92, 1.08)
        x = np.interp(np.arange(0, len(wav), speed), np.arange(len(wav)), wav)
        x = np.pad(x, rng.integers(0, 3200, 2))
        rate = rng.uniform(.8, 1.2)
        start = rng.integers(0, len(bed))
        positions = start + np.arange(len(x))*rate
        offset = positions.astype(int)
        blend = positions - offset
        fragment = bed[offset % len(bed)]*(1-blend) + bed[(offset+1) % len(bed)]*blend
        # A simple tilt varies the relative weight of bass and high frequencies.
        fragment[1:] -= rng.uniform(-.4, .93)*fragment[:-1]
        ratio = 10**(-(db+rng.uniform(-1, 1))/20)
        yield x + fragment * (np.linalg.norm(x)/max(np.linalg.norm(fragment), 1e-9)) * ratio


def training(root, bed=None):
    rng = np.random.default_rng(SEED)
    music_rng = np.random.default_rng(SEED+1)
    x, y = [], []
    for name, source in (("VKYC dev", dev_recordings(root / "vkyc")), ("Piper", synthetic(root, rng))):
        count = 0
        for label, wav in source:
            count += 1
            for i in range(6):
                rate = 1 if i == 0 else rng.uniform(.92, 1.08)
                raw = np.interp(np.arange(0, len(wav), rate), np.arange(len(wav)), wav)
                if i >= 2:
                    raw = np.pad(raw, rng.integers(0, 5200, 2))
                    t = np.arange(len(raw)) / 16000
                    noise = rng.standard_normal(len(raw)) + rng.uniform(0, 2)*np.sin(2*np.pi*rng.uniform(60,150)*t)
                    raw += noise * np.linalg.norm(raw) / max(np.linalg.norm(noise), 1e-6) * 10**(-rng.uniform(7,28)/20)
                x.append(features(raw))
                y.append(label)
            if bed is not None:
                for mix in mixes(wav, bed, music_rng):
                    x.append(features(mix))
                    y.append(label)
        print(name, count, "utterances before augmentation", flush=True)
    return np.asarray(x), np.asarray(y)


def train(x, y):
    # A small three-way classifier. User-facing code may only veto the ASR candidate.
    rng = np.random.default_rng(SEED)
    n = len(x)
    mean = x.mean(axis=0)
    scale = 1/np.maximum(x.std(axis=0), .08)
    z = (x - mean)*scale
    weights = n / (3*np.bincount(y))
    params = [rng.normal(0, .025, (DIM, HIDDEN)).astype('f'), np.zeros(HIDDEN, 'f'),
              rng.normal(0, .12, (HIDDEN, 3)).astype('f'), np.zeros(3, 'f')]
    w, b, v, c = params
    m = [np.zeros_like(p) for p in params]
    s = [np.zeros_like(p) for p in params]
    step = 0
    for epoch in range(45):
        ids = rng.permutation(n)
        for offset in range(0, n, 128):
            step += 1
            ix = ids[offset:offset+128]
            a = z[ix]
            h = np.maximum(0, a @ w + b)
            mask = (rng.random(h.shape) >= .2).astype('f') * 1.25
            u = (h*mask) @ v + c
            d = np.exp(u - u.max(axis=1, keepdims=True))
            d /= d.sum(axis=1, keepdims=True)
            d[np.arange(len(ix)), y[ix]] -= 1
            d *= (weights[y[ix]]/len(ix))[:, None]
            dh = (d @ v.T) * mask * (h > 0)
            grads = [a.T @ dh + .0003*w, dh.sum(axis=0), (h*mask).T @ d + .0003*v, d.sum(axis=0)]
            for i, (p, g) in enumerate(zip(params, grads)):
                m[i] = .9*m[i] + .1*g
                s[i] = .999*s[i] + .001*g*g
                p -= (.001 if epoch < 30 else .0003) * m[i]/(1-.9**step)/(np.sqrt(s[i]/(1-.999**step)) + 1e-8)
    return [mean, scale, *params]


def scores(x, params):
    mean, scale, w, b, v, c = params
    a = np.maximum(0, ((x - mean)*scale) @ w + b) @ v + c
    p = np.exp(a-a.max(axis=1, keepdims=True))
    return p/p.sum(axis=1, keepdims=True)


def check(root, params):
    for name in ["vkyc/dev.zip", "pairs/eval.zip", "pairs-noise/eval.zip", "negative/eval.zip",
                 "negative-noise/eval.zip", "off/eval.zip", "scenario/eval.zip", "noise/eval.zip"]:
        x, y = [], []
        with zipfile.ZipFile(root/name) as z:
            for i in range(len(z.namelist())//2):
                x.append(features(np.frombuffer(z.read(f"{i}.wav")[44:], "<i2").astype(float)/32768))
                text = z.read(f"{i}.ref").decode().lower()
                y.append(WORDS.index(text) if text in WORDS else 2)
        p = scores(np.array(x), params)
        y = np.array(y)
        for k in (0, 1):
            pos, neg = p[y == k, k], p[y == 2, k]
            print(name, k, "targets", len(pos), "at .5/.8/.95", [int((pos >= t).sum()) for t in (.5,.8,.95)],
                  "highest rival", round(float(neg.max()), 4), "over .8", int((neg >= .8).sum()))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--music", type=Path, help="Separate 48 kHz training background, never the scoring track")
    args = cli.parse_args()
    repo = Path(__file__).resolve().parents[1]
    if args.lab.resolve().is_relative_to(repo) or args.output.resolve().is_relative_to(repo):
        raise ValueError("Keep source and weights outside the checkout")
    if args.output.exists():
        raise FileExistsError("Use a new verifier output")
    bed = None
    if args.music:
        from pipeline_samples import instrumental
        bed = instrumental(args.music)
        print("Training background SHA-256", hashlib.sha256(args.music.read_bytes()).hexdigest())
    x, y = training(args.lab, bed)
    print(len(x), "training instances", flush=True)
    params = train(x, y)
    check(args.lab, params)
    raw = b"".join(a.astype("<f4").tobytes() for a in params)
    if not np.isfinite(np.frombuffer(raw, "<f4")).all():
        raise ValueError("Invalid trained parameters")
    with args.output.open("xb") as f:
        f.write(raw)
    print(len(raw), "bytes", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
