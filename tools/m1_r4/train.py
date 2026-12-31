"""Single-token-per-frame RNN-T joiner tuning against a frozen R4 lattice."""
from adapt import TARGET, paths, sha
import argparse
import csv
from pathlib import Path
import numpy as np
import onnx


def alignment(blank, emit):
    """Log likelihood and arc posteriors. Each frame consumes blank OR one token."""
    frames, states = blank.shape
    if emit.shape != (frames, states-1) or frames < states-1:
        raise ValueError("Invalid lattice shape")
    alpha = np.full((frames+1, states), -np.inf)
    beta = np.full_like(alpha, -np.inf)
    alpha[0, 0] = beta[frames, -1] = 0.
    for t in range(frames):
        alpha[t+1] = alpha[t] + blank[t]
        alpha[t+1, 1:] = np.logaddexp(alpha[t+1, 1:], alpha[t, :-1] + emit[t])
    for t in range(frames-1, -1, -1):
        beta[t] = beta[t+1] + blank[t]
        beta[t, :-1] = np.logaddexp(beta[t, :-1], beta[t+1, 1:] + emit[t])
    z = alpha[-1, -1]
    if not np.isfinite(z) or abs(z - beta[0, 0]) > 1e-5:
        raise ArithmeticError("RNN-T forward/backward mismatch")
    return z, np.exp(alpha[:-1]+blank+beta[1:]-z), np.exp(alpha[:-1, :-1]+emit+beta[1:, 1:]-z)


def loss(row, update):
    # Changes in logits only for trainable word pieces. All other 1997
    # logits, including blank, are accounted for in the softmax denominator.
    h = row["h"]
    pred = row["selected"] + h @ update[:-1] + update[-1]
    norm = np.logaddexp(row["other"], np.logaddexp.reduce(pred, axis=-1))
    emit = row["emitted"].copy()
    for u, k in row["mapping"]:
        emit[:, u] = pred[:, u, k]
    z, p0, p1 = alignment(row["blank"]-norm, emit-norm[:, :-1])
    p0[:, :-1] += p1
    grad = np.exp(pred-norm[..., None])*p0[..., None]
    for u, k in row["mapping"]:
        grad[:, u, k] -= p1[:, u]
    g = grad.reshape(-1, len(TARGET))
    return -z, np.vstack((h.reshape(-1, h.shape[-1]).T @ g, g.sum(axis=0)))


def load(cache, expected=(366, 89)):
    count = int((cache / "complete").read_text())
    train, dev = [], []
    for i in range(count):
        with np.load(cache / f"{i:04}.npz", allow_pickle=False) as f:
            row = dict(f)
        row["mapping"] = np.argwhere(row["target"][:, None] == TARGET)
        (dev if row["dev"] else train).append(row)
    if (len(train), len(dev)) != expected:
        raise ValueError("Missing training or validation samples")
    return train, dev


def check_export(base, trial):
    original = onnx.load(base, load_external_data=False)
    candidate = onnx.load(trial, load_external_data=False)
    onnx.checker.check_model(candidate)
    fixed = np.delete(np.arange(2000), TARGET)
    changed = {}
    for a, b in zip(original.graph.initializer, candidate.graph.initializer, strict=True):
        if a.name != b.name or a.data_type != b.data_type or a.dims != b.dims:
            raise ValueError("Changed initializer contract")
        if a.name not in ("output_linear.weight_quantized", "output_linear.bias"):
            continue
        x, y = map(onnx.numpy_helper.to_array, (a, b))
        if not np.array_equal(x[..., fixed], y[..., fixed]) or not np.isfinite(y).all():
            raise ValueError("Changes outside the three trainable token columns")
        changed[a.name] = np.count_nonzero(x != y)
        b.CopyFrom(a)
    if candidate != original or len(changed) != 2 or not all(changed.values()):
        raise ValueError("Unexpected graph or unchanged model")
    return changed


def fit(work, source, constrained=False):
    train, dev = load(work / "lattice-v2")
    if constrained:
        contrasts, _ = load(work / "contrast-v1", (144, 0))
        train.extend(contrasts)
    net = onnx.load(source / "r4-joiner.onnx", load_external_data=False)
    arrays = {p.name: onnx.numpy_helper.to_array(p).copy() for p in net.graph.initializer}
    scale = float(arrays["output_linear.weight_scale"].item())
    w = arrays["output_linear.weight_quantized"]
    bias = arrays["output_linear.bias"]
    original = w[:, TARGET].astype(float)
    step = np.zeros((513, len(TARGET)))
    m, v = np.zeros_like(step), np.zeros_like(step)
    rng = np.random.default_rng(58107)
    best, iteration = np.inf, 0
    suffix = "-contrast" if constrained else ""
    output = work / f"candidate{suffix}.onnx"
    if output.exists():
        raise FileExistsError("Keep the frozen model and use a new directory")

    def rounded():
        ints = np.clip(original + np.rint(step[:-1]/scale), -127, 127)
        return np.vstack(((ints-original)*scale, step[-1]))

    with (work / f"training{suffix}.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("epoch", "trainCount", "devCount", "meanDevNll", "changedIntWeights"))
        for epoch in range(13):
            if epoch:
                order = rng.permutation(len(train))
                for start in range(0, len(order), 24):
                    iteration += 1
                    batch = order[start:start+24]
                    g = sum(loss(train[i], step)[1] for i in batch) / len(batch)
                    g += (1. if constrained else .35) * step
                    m = .9*m + .1*g
                    v = .999*v + .001*g*g
                    step -= .002 * (m / (1-.9**iteration)) / (np.sqrt(v / (1-.999**iteration)) + 1e-8)
            q = rounded()
            val = np.mean([loss(row, q)[0] for row in dev])
            line = epoch, len(train), len(dev), round(float(val), 6), int(np.count_nonzero(q[:-1]))
            print("dev", *line, flush=True)
            writer.writerow(line)
            f.flush()
            if val < best:
                best, chosen, best_epoch = val, q, epoch
    if not best_epoch:
        raise ValueError("No improvement against initial joiner")
    w[:, TARGET] = np.rint(original + chosen[:-1]/scale).astype(np.int8)
    bias[TARGET] += chosen[-1]
    for p in net.graph.initializer:
        if p.name in ("output_linear.weight_quantized", "output_linear.bias"):
            p.CopyFrom(onnx.numpy_helper.from_array(arrays[p.name], name=p.name))
    onnx.checker.check_model(net)
    with output.open("xb") as dest:
        dest.write(net.SerializeToString())
    print("Updated parameters", check_export(source / "r4-joiner.onnx", output))
    print("Selected", best_epoch, sha(output))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--constrained", action="store_true")
    args = cli.parse_args()
    fit(*paths(args.lab), args.constrained)
