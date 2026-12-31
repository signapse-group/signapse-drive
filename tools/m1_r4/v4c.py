"""Fit a conservative NHẠC column against competitor frames in the training lattices."""
from v4 import inputs, arrays, mean_loss, TARGET, WEIGHT, check_export, sha
import argparse
import csv
import hashlib
from pathlib import Path
import numpy as np
import onnx
from train import alignment

V4B = "485fe104d9750b186e4ae1b808af400c763c1f87b0dfaf18ac15ee470d924fee"


def summary(row, init):
    # Pool frames where the second token might be decoded as NHẠC.
    logits = row["selected"] + row["h"] @ init[:-1] + init[-1]
    norm = np.logaddexp(row["other"], np.logaddexp.reduce(logits, axis=-1))
    emit = row["emitted"].copy()
    for u, k in row["mapping"]:
        emit[:, u] = logits[:, u, k]
    _, p0, p1 = alignment(row["blank"]-norm, emit-norm[:, :-1])
    weights = (p0[:, 1]+p1[:, 1]) * np.exp(logits[:, 1, 1]-norm[:, 1])
    return np.average(row["h"][:, 1], axis=0, weights=weights)


def fit(lab, verify=False):
    dest, model, net, v3, scale, init, train, dev, contrast = inputs(lab)
    previous = dest/"candidate-v4b.onnx"
    if sha(previous) != V4B:
        raise ValueError("V4b pin mismatch")
    prior = arrays(onnx.load(previous, load_external_data=False))
    delta = prior[WEIGHT][:, TARGET].astype(float)-v3[WEIGHT][:, TARGET]
    features, offsets = [], []
    for rows, synthetic in ((train, False), (contrast, True)):
        for row in rows:
            if row["target"][0] not in TARGET[[0, 2]]:
                continue
            x = summary(row, init)
            if synthetic:
                # Reduce attraction to a competing word, relative to R.
                goal = min(0., -.3 - (x @ init[:-1, 1] + init[-1, 1]))
            elif row["target"][1] == TARGET[1]:
                goal = .3 + x @ delta[:, 1] * scale
            else:
                goal = 0.
            features.append(x)
            offsets.append(goal / scale)
    X, y = np.stack(features), np.array(offsets)
    # Penalize large changes to the V3 NHẠC column. Use the same
    # stochastic rounding scheme as V4b with the ridge residual.
    real = np.linalg.solve(X.T @ X + 128*np.eye(X.shape[1]), X.T @ y)
    rng = np.random.default_rng(5901)
    q = min((np.floor(real+rng.random(real.shape)) for _ in range(128)),
            key=lambda t: np.linalg.norm(X @ (t-real)))
    delta[:, 1] = q
    measured = init.copy()
    measured[:-1] += scale * delta
    continuous = measured.copy()
    continuous[:-1, 1] += scale * (real-q)
    row = [len(y), np.count_nonzero(delta), mean_loss(dev, continuous),
           mean_loss(dev, measured), mean_loss(contrast, measured)]
    print(row, flush=True)
    if not verify:
        write_metrics(dest, row)
    weights = v3[WEIGHT][:, TARGET].astype(float) + delta
    if np.abs(weights).max() > 127:
        raise ValueError("Weight out of range")
    v3[WEIGHT][:, TARGET] = weights.astype(np.int8)
    for arr in net.graph.initializer:
        if arr.name == WEIGHT:
            arr.CopyFrom(onnx.numpy_helper.from_array(v3[WEIGHT], name=WEIGHT))
    onnx.checker.check_model(net)
    output = dest / "candidate-v4c.onnx"
    payload = net.SerializeToString()
    pin = "8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34"
    if hashlib.sha256(payload).hexdigest() != pin:
        raise ValueError("Non-reproducible V4c export")
    if verify:
        if sha(output) != pin:
            raise ValueError("Saved V4c does not match export")
    else:
        with output.open("xb") as f:
            f.write(payload)
    print(check_export(model/"r4-joiner.onnx", output), sha(output))


def write_metrics(dest, row):
    with (dest/"training-c.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["features","intChanges","devContinuous","devInt8","contrastInt8"])
        writer.writerow(row)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    fit(args.lab.resolve(), args.verify)
