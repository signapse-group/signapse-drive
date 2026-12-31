"""Local M1.3 onset filter for research. No command generation or dispatch."""

import argparse
import hashlib
from pathlib import Path
import zipfile

import numpy as np

from pipeline_report import from_folder, parse
from pipeline_samples import instrumental
from vn_wake import order


def features(x, start):
    # Use a bounded prefix at the VAD onset. Skip no audio in ASR.
    a = max(0, start - 640)
    segment = x[a : a + 15440]
    if len(segment) < 320 or np.max(np.abs(segment)) < 1.0e-5:
        return np.zeros((64, 25), "f")
    y = segment.astype("d") * (0.6 / np.max(abs(segment)))
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, (0, 15440 - len(y))), 320)[::240]
    levels = np.sqrt(np.mean(frames * frames, 1))
    levels /= max(1.0e-9, max(levels))
    power = np.abs(np.fft.rfft(frames * np.hanning(320)))[:, 3:99] ** 2
    bands = power.reshape(64, 24, 4).sum(2)
    floor = np.sort(bands, axis=0)[12]
    strength = np.log1p(bands / (0.02 + floor))
    strength /= np.maximum(np.linalg.norm(strength, axis=1, keepdims=True), 1.0)
    return np.column_stack([strength, levels]).astype("f")


def pool(x, w, b):
    # Width three, stride one, followed by ReLU and width-two max pooling.
    n, t, c = x.shape
    m = (t - 2) // 2
    z = np.concatenate([x[:, a : a + 2 * m, :] for a in range(3)], axis=2).reshape(-1, c * 3)
    h = (z @ w + b).reshape(n, m, 2, len(b))
    y = np.maximum(0, h.max(axis=2))
    return y, (x.shape, z, h, y)


def grad(d, cache, w, need=True):
    shape, z, h, y = cache
    a = h[:, :, 0, :]
    b = h[:, :, 1, :]
    dx = np.stack([d * ((a > 0) & (a >= b)), d * ((b > 0) & (b > a))], axis=2).reshape(-1, w.shape[1])
    dw = z.T @ dx
    db = dx.sum(0)
    if not need:
        return None, dw, db
    dx = dx @ w.T
    n, t, c = shape
    dx = dx.reshape(n, -1, 3, c)
    back = np.zeros(shape, "f")
    for a in range(3):
        back[:, a : a + dx.shape[1], :] += dx[:, :, a, :]
    return back, dw, db


def train(x, y):
    rng = np.random.default_rng(330791)
    avg = x.mean((0, 1))
    scale = 1 / np.maximum(x.std((0, 1)), 0.05)
    x = (x - avg) * scale
    weights = len(y) / (3 * np.bincount(y))
    parameters = []
    for k, h in [(75, 16), (48, 24), (336, 32), (32, 3)]:
        parameters.extend([rng.normal(0, (2 / k) ** 0.5, (k, h)).astype("f"), np.zeros(h, "f")])
    w1, b1, w2, b2, u, a, v, b = parameters
    m = [np.zeros_like(p) for p in parameters]
    r = [np.zeros_like(p) for p in parameters]
    i = 0
    for epoch in range(28):
        order = rng.permutation(len(x))
        hits = 0
        for at in range(0, len(order), 128):
            ids = order[at : at + 128]
            n = len(ids)
            i += 1
            h1, c1 = pool(x[ids], w1, b1)
            h2, c2 = pool(h1, w2, b2)
            flat = h2.reshape(n, -1)
            hidden = np.maximum(0, flat @ u + a)
            drop = (rng.random(hidden.shape) >= 0.2).astype("f") * 1.25
            logits = (hidden * drop) @ v + b
            hits += int((logits.argmax(1) == y[ids]).sum())
            d = np.exp(logits - logits.max(1, keepdims=True))
            d /= d.sum(1, keepdims=True)
            d[np.arange(n), y[ids]] -= 1
            d *= (weights[y[ids]] / n)[:, None]
            dh = (d @ v.T) * drop * (hidden > 0)
            dout, dw2, db2 = grad((dh @ u.T).reshape(h2.shape), c2, w2)
            _, dw1, db1 = grad(dout, c1, w1, False)
            grads = [dw1, db1, dw2, db2, flat.T @ dh, dh.sum(0), (hidden * drop).T @ d, d.sum(0)]
            for j, (p, g) in enumerate(zip(parameters, grads)):
                if j % 2 == 0:
                    g += 0.0002 * p
                m[j] = 0.9 * m[j] + 0.1 * g
                r[j] = 0.999 * r[j] + 0.001 * g * g
                p -= (
                    (0.001 if epoch < 19 else 0.0003)
                    * m[j]
                    / (1 - 0.9**i)
                    / (np.sqrt(r[j] / (1 - 0.999**i)) + 1.0e-8)
                )
        if epoch % 3 == 0:
            print("epoch", epoch + 1, "training hits", hits, "/", len(y), flush=True)
    return [avg, scale, *parameters]


def infer(x, params):
    avg, scale, w1, b1, w2, b2, u, a, v, b = params
    h, _ = pool((x - avg) * scale, w1, b1)
    h, _ = pool(h, w2, b2)
    z = np.maximum(0, h.reshape(len(x), -1) @ u + a) @ v + b
    z = np.exp(z - z.max(1, keepdims=True))
    return z / z.sum(1, keepdims=True)


def real(root, folder, number, noise=False):
    group = ("noise" if noise else "calls") + str(number)
    name = "vnslu-" + group + "-vi-r4-opt-REPEAT-1-01"
    row = next(m for m in from_folder(folder) if m["batch"] == name)
    path = root / "vnslu" / (group + ".zip")
    if hashlib.sha256(path.read_bytes()).hexdigest() != row["inputSha"].lower():
        raise ValueError("Inconsistent recording")
    cases = parse(folder / (name + ".txt"))[-1]
    with zipfile.ZipFile(path) as z:
        for i, (case, tag) in enumerate(zip(cases, order(number), strict=True)):
            x = np.frombuffer(z.read(f"{i + 2}.wav")[44:], "<i2").astype(float) / 32768
            label = 0 if tag == "call" else 1 if tag == "rival" else 2
            yield x, max(0, int(case["speechStart"])), label


def piper(root, rng):
    from piper_tts import PiperVoice, SynthesisConfig

    speaker = PiperVoice.load(str(root / "vi_VN-vais1000-medium.onnx"))
    endings = [
        "",
        "mở cửa",
        "mở bản đồ",
        "mở quạt",
        "dừng phát nhạc",
        "tắt nhạc",
        "mở đèn",
        "tìm quán ăn",
        "bài trước",
        "dẫn đường về nhà",
    ]
    rivals = ["mới", "ư", "ới", "thôi", "này", "à", "đâu", "còn đó không", "giúp tôi"]
    for label, items in enumerate(
        (
            ["trợ lý ơi " + t for t in endings],
            ["trợ lý " + s for s in rivals],
            [
                "chợ lớn ơi",
                "cháu Lý ơi",
                "ông Lý ơi",
                "chú Lý ơi",
                "chị My ơi",
                "đừng gọi trợ lý ơi",
                "từ khóa trợ lý ơi",
                "tôi gọi trợ lý ơi",
                "mở bản đồ",
                "đừng tắt nhạc",
            ],
        )
    ):
        for i, text in enumerate(items):
            for _ in range(8 if label == 0 else 6):
                ending = " " + endings[rng.integers(1, len(endings))] if label == 1 and i < 6 else ""
                cfg = SynthesisConfig(length_scale=float(rng.uniform(0.79, 1.36)))
                buf = b"".join(
                    c.audio_int16_bytes for c in speaker.synthesize((text + ending).strip(), cfg)
                )
                signal = np.frombuffer(buf, "<i2").astype(float) / 32768
                x = np.interp(
                    np.arange(0, len(signal), speaker.config.sample_rate / 16000),
                    np.arange(len(signal)),
                    signal,
                )
                active = np.flatnonzero(abs(x) > max(0.002, np.max(abs(x)) * 0.035))
                if len(active):
                    yield np.pad(x, (4000, 0)), 4000 + int(active[0]), label


def prepare(root, folder, music, two):
    bed = instrumental(music)
    rng = np.random.default_rng(330858)
    bank = []

    def add(signal, onset, label, repeat):
        # Align to a measured or synthesized onset, with speed, delay and level changes.
        pos = min(onset, 4000)
        clip = signal[onset - pos : onset + 22400]
        if len(clip) < 320 or not np.any(clip):
            return
        for i in range(repeat):
            speed = 1 if i == 0 else rng.uniform(0.87, 1.16)
            x = np.interp(np.arange(0, len(clip), speed), np.arange(len(clip)), clip)
            at = round(pos / speed) + (0 if i == 0 else int(rng.integers(-1000, 1100)))
            if i % 3:
                if i % 3 == 1:
                    n = rng.standard_normal(len(x)) + 1.5 * np.sin(
                        2 * np.pi * rng.uniform(65, 160) * np.arange(len(x)) / 16000
                    )
                else:
                    index = int(rng.integers(0, len(bed) - len(x)))
                    n = bed[index : index + len(x)]
                x += (
                    n
                    * (np.linalg.norm(x) / max(np.linalg.norm(n), 1.0e-9))
                    * 10 ** (-rng.uniform(1, 22) / 20)
                )
            bank.append((features(x, at), label))

    for number in range(1, 3 if two else 2):
        for x, onset, label in real(root, folder, number):
            add(x, onset, label, 42 if label < 2 else 16)
    for x, onset, label in piper(root, rng):
        add(x, onset, label, 7)
    for name in ["dev.zip", "vkyc/dev.zip"]:
        with zipfile.ZipFile(root / name) as z:
            for i in range(len(z.namelist()) // 2):
                x = np.frombuffer(z.read(f"{i}.wav")[44:], "<i2").astype(float) / 32768
                active = np.flatnonzero(abs(x) > 0.04 * np.max(abs(x)))
                if len(active):
                    add(x, int(active[0]), 2, 6)
    print("Training counts", np.bincount([item[1] for item in bank]), flush=True)
    x, y = zip(*bank)
    return train(np.stack(x), np.asarray(y))


def save(params, output):
    arr = b"".join(x.astype("<f4").tobytes() for x in params)
    if len(arr) != 53300 or not np.isfinite(np.frombuffer(arr, "<f4")).all():
        raise ValueError("Invalid weights")
    with output.open("xb") as f:
        f.write(arr)
    print(len(arr), hashlib.sha256(arr).hexdigest())


def screen(root, folder, params):
    for noise in (False, True):
        for number in (1, 2):
            rows = list(real(root, folder, number, noise))
            tr = np.array([k for x, a, k in rows])
            x = np.stack([features(signal, at) for signal, at, _ in rows])
            p = infer(x, params)[:, 0]
            for group in range(3):
                sub = p[tr == group]
                print(
                    number,
                    "noise",
                    noise,
                    "class",
                    group,
                    "size",
                    len(sub),
                    "at thresholds",
                    {limit: int((sub >= limit).sum()) for limit in (0.25, 0.5, 0.75, 0.9, 0.97, 0.98, 0.99, 0.999)},
                    "max",
                    round(float(max(sub)), 6),
                    flush=True,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("reports", type=Path)
    parser.add_argument("training_bed", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--two", action="store_true")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    if (
        any(
            path.resolve().is_relative_to(repo)
            for path in (args.lab, args.reports, args.training_bed, args.output)
        )
        or args.output.exists()
    ):
        parser.error("Use private working files and a fresh output outside Git")
    weights = prepare(args.lab, args.reports, args.training_bed, args.two)
    save(weights, args.output)
    screen(args.lab, args.reports, weights)
