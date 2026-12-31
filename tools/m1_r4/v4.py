"""One projected INT8 update from V3. Only train and validation lattices enter fit()."""
from adapt import TARGET, paths, sha, REPO, validate_row
from train import check_export, load, loss
from trust import V2, limit
import argparse
import csv
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import numpy as np
import onnx

V3 = "31a2470836e4fe3b510fe745dac8380e7c19da3c62ddc1ff66973e9ff7f41887"
WEIGHT = "output_linear.weight_quantized"
BIAS = "output_linear.bias"


def arrays(net):
    return {a.name: onnx.numpy_helper.to_array(a).copy() for a in net.graph.initializer}


def mean_loss(rows, delta):
    return np.mean([loss(row, delta)[0] for row in rows])


def checked_lattice(folder, expected, counts):
    digest = hashlib.sha256()
    for entry in sorted(folder.glob("*.npz")):
        digest.update(bytes.fromhex(sha(entry)))
    if digest.hexdigest() != expected:
        raise ValueError(f"Unexpected cached features in {folder.name}")
    return load(folder, counts)


def inputs(lab):
    work, model = paths(lab)
    old = work / "candidate-half.onnx"
    if sha(old) != V3 or sha(work/"candidate-contrast.onnx") != V2:
        raise ValueError("Unexpected starting point")
    dest = lab / "research-r4-v4"
    if dest.resolve().is_relative_to(REPO):
        raise ValueError("Use private lab outside checkout")
    dest.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=dest) as tmp:
        shutil.copyfile(work/"candidate-contrast.onnx", Path(tmp)/"candidate-contrast.onnx")
        limit(Path(tmp), model)
        if sha(Path(tmp)/old.name) != V3:
            raise ValueError("Could not reproduce V3")
    base = arrays(onnx.load(model/"r4-joiner.onnx", load_external_data=False))
    net = onnx.load(old, load_external_data=False)
    v3 = arrays(net)
    scale = v3["output_linear.weight_scale"].item()
    init = np.vstack(((v3[WEIGHT][:, TARGET].astype(float)-base[WEIGHT][:, TARGET])*scale,
                      v3[BIAS][TARGET].astype(float)-base[BIAS][TARGET]))
    train, dev = checked_lattice(
        work/"lattice-v2", "8806a80c33e2091f614c0cd946c35936492823a5353a456462f959b27c5840ba", (366, 89))
    contrast, _ = checked_lattice(
        work/"contrast-v1", "ea059a560bef29723d7d0df330fcdbbfe2e3ad5b8b9569331e21e87666c17463", (144, 0))
    for rows, flag in ((train, False), (dev, True), (contrast, False)):
        for row in rows:
            validate_row(row, flag, row["target"])
    return dest, model, net, v3, scale, init, train, dev, contrast


def fit(lab, nearest=False, verify=False):
    dest, model, net, v3, scale, init, train, dev, contrast = inputs(lab)
    # Project out the shared directions with the largest absolute response
    # on synthetic contrasts. Aim to avoid a generic boost to all similar sounds.
    g = np.mean([loss(row, init)[1] for row in train], axis=0)
    negatives = np.stack([loss(row, init)[1] for row in contrast])
    update = np.zeros_like(init)
    for k in (1, 2):
        _, _, basis = np.linalg.svd(negatives[:, :-1, k], full_matrices=False)
        sub = basis[:16]
        direction = sub.T @ (sub @ g[:-1, k]) - g[:-1, k]
        update[:-1, k] = direction / np.linalg.norm(direction)
    grid, rounded = [], {}
    for radius in (0, 4, 8, 12, 16):
        raw = radius * update
        # Preserve projections in INT8 by minimizing residual on the training
        # contrasts over deterministic, unbiased stochastic rounding trials.
        rng = np.random.default_rng(5901)
        def penalty(u):
            diff = (u-raw).reshape(-1)
            return np.linalg.norm(negatives.reshape(len(contrast), -1) @ diff)
        q = np.rint(raw) if nearest else min((np.floor(raw+rng.random(raw.shape)) for _ in range(128)), key=penalty)
        rounded[radius] = q
        delta = init + q*scale
        grid.append((radius, int(np.count_nonzero(q)), mean_loss(dev, init+raw*scale),
                     mean_loss(dev, delta), mean_loss(contrast, delta)))
        print(grid[-1], flush=True)
    if not verify:
        record_grid(dest/("training.csv" if nearest else "training-b.csv"), grid)
    radius = min((row for row in grid if row[-1] <= grid[0][-1]+.01), key=lambda row: row[3])[0]
    if radius == 0:
        raise ValueError("No valid update")
    weights = v3[WEIGHT][:, TARGET].astype(float) + rounded[radius][:-1]
    if np.abs(weights).max() > 127:
        raise ValueError("Weight out of range")
    v3[WEIGHT][:, TARGET] = weights.astype(np.int8)
    for arr in net.graph.initializer:
        if arr.name == WEIGHT:
            arr.CopyFrom(onnx.numpy_helper.from_array(v3[WEIGHT], name=WEIGHT))
    onnx.checker.check_model(net)
    output = dest / ("candidate-v4.onnx" if nearest else "candidate-v4b.onnx")
    payload = net.SerializeToString()
    pin = ("03ffa93b9be1a37ba426688305bb6a721bddccccbbc0442ea595558aeea788d7" if nearest else
           "485fe104d9750b186e4ae1b808af400c763c1f87b0dfaf18ac15ee470d924fee")
    if hashlib.sha256(payload).hexdigest() != pin:
        raise ValueError("Non-reproducible V4 export")
    if verify:
        if sha(output) != pin:
            raise ValueError("Saved V4 does not match export")
    else:
        with output.open("xb") as f:
            f.write(payload)
    print("radius", radius, check_export(model/"r4-joiner.onnx", output), sha(output))


def record_grid(path, grid):
    with path.open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["radius","intChanges","devContinuous","devInt8","contrastInt8"])
        writer.writerows(grid)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--nearest", action="store_true", help="Reproduce V4a, the nearest rounding control")
    cli.add_argument("--verify", action="store_true", help="Recompute in memory and compare to existing export")
    args = cli.parse_args()
    fit(args.lab.resolve(), args.nearest, args.verify)

