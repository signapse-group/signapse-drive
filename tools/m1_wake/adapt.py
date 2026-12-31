"""Adapt only on the two original training batches. Export identical weights for JVM and ONNX."""
from worker_priority import configure
configure()

import argparse
import zipfile
from pathlib import Path
import numpy as np
import onnxruntime as ort

from fit import PIN, BED, instrumental, from_folder, parse, order
from screen import REPO, digest
from temporal import SAMPLES, spectrum, normalize, network, backward
from export_wake import export, verify


def augment(lab, track):
    if digest(track) != BED:
        raise ValueError("Unexpected music")
    bed = instrumental(track)
    rng = np.random.default_rng(44019)
    source = lab / "m15-r-humanwake"
    samples, labels = [], []
    for number, pin in enumerate(PIN, 1):
        path = lab / f"vnslu/calls{number}.zip"
        batch = f"vnslu-calls{number}-vi-r4-opt-PREFIX-1-01"
        row = next(r for r in from_folder(source) if r["batch"] == batch)
        if digest(path) != pin or row["inputSha"].lower() != pin:
            raise ValueError("Original training split required")
        cases = parse(source / (batch+".txt"))[-1]
        with zipfile.ZipFile(path) as z:
            for i, (case, tag) in enumerate(zip(cases, order(number), strict=True)):
                x = np.frombuffer(z.read(f"{i+2}.wav")[44:], "<i2").astype("f") / 32768
                y = 0 if tag == "call" else 1 if tag == "rival" else 2
                if case["keyword"] != (y == 0):
                    raise ValueError("Changed labels")
                onset = max(0, int(case["speechStart"]))
                for j in range((18, 30, 10)[y]):
                    offset = rng.integers(3200, 6401)
                    scale = rng.uniform(.84, 1.16)
                    s = np.interp(onset + (np.arange(SAMPLES)-offset)*scale,
                                  np.arange(len(x)), x, left=0, right=0)
                    if j % 2:
                        delay = rng.integers(240, 1550)
                        s[delay:] += rng.uniform(.07, .38)*s[:-delay]
                    if j % 3:
                        k = rng.integers(len(bed)-SAMPLES)
                        b = bed[k:k+SAMPLES]
                        s += b * (np.linalg.norm(s)/max(np.linalg.norm(b), 1e-8))*10**(-rng.uniform(3, 20)/20)
                    samples.append(spectrum(s.astype("f")))
                    labels.append(y)
    return np.stack(samples), np.array(labels)


def adapt(params, raw, y):
    mu, sd, *p = params
    rng = np.random.default_rng(88013)
    x = (normalize(raw)-mu)/sd
    m, v = [[np.zeros_like(t) for t in p] for _ in range(2)]
    step = 0
    for epoch in range(4):
        order = rng.permutation(len(x))
        for i in range(0, len(x), 96):
            ix = order[i:i+96]
            step += 1
            pred, cache = network(x[ix], p, rng)
            pred[np.arange(len(ix)), y[ix]] -= 1
            for k, grad in enumerate(backward(cache, p, pred/len(ix))):
                m[k] = .9*m[k]+.1*grad
                v[k] = .999*v[k]+.001*grad*grad
                p[k] -= .00008*(m[k]/(1-.9**step))/(np.sqrt(v[k]/(1-.999**step))+1e-8)
        print("epoch", epoch+1, "training correct", (network(x, p)[0].argmax(1)==y).sum(), len(y))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("music", type=Path)
    args = cli.parse_args()
    root = args.lab.resolve()
    folder = (root/"research-wake-v2").resolve()
    if root.is_relative_to(REPO) or folder.parent != root:
        cli.error("External Lab required")
    folder.mkdir(exist_ok=True)
    base = root/"research-wake/temporal.npz"
    if digest(base) != "fc3cef66d8df9b2dc76a11016e723b38654b1d87bf4fb424973ec708ba265563":
        raise ValueError("Unexpected baseline")
    with np.load(base, allow_pickle=False) as f:
        params = [f[k] for k in f.files]
    if export(params) != (base.with_suffix(".onnx")).read_bytes():
        raise ValueError("Changed exporter")
    raw, y = augment(root, args.music)
    print("Augmented", np.bincount(y))
    adapt(params, raw, y)
    data = export(params)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    engine = ort.InferenceSession(data, opts, providers=["CPUExecutionProvider"])
    print("Parity", verify(engine, params, raw))
    for name, payload in [("temporal.onnx", data), ("temporal.f32", b"".join(p.astype("<f4").tobytes() for p in params))]:
        target = folder/name
        if not target.exists():
            with target.open("xb") as out:
                out.write(payload)
        if target.read_bytes() != payload:
            raise FileExistsError(target)
        print(name, len(payload), digest(target))


if __name__ == "__main__":
    main()
