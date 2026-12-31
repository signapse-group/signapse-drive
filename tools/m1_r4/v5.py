"""PC-only V4c residual fit using fixed RNN-T states, without held-out inputs."""
from v4 import inputs, arrays, TARGET, WEIGHT, check_export, sha, REPO, loss
from train import alignment
import argparse
import csv
import ctypes
import hashlib
import os
from pathlib import Path
import time
import numpy as np
import onnx

V4C = "8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34"


def yield_to_emulator():
    # Never keep the Android mutex during PC work. Pause while it is in use.
    if os.name != "nt":
        return
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    dll.OpenMutexW.restype = ctypes.c_void_p
    while True:
        handle = dll.OpenMutexW(0x100001, False, "Signapse.Drive.DockerAndroid.v1")
        if not handle:
            if ctypes.get_last_error() != 2:
                raise ctypes.WinError(ctypes.get_last_error())
            return
        h = ctypes.c_void_p(handle)
        try:
            result = dll.WaitForSingleObject(h, 0)
            if result in (0, 128):
                if not dll.ReleaseMutex(h):
                    raise ctypes.WinError(ctypes.get_last_error())
                return
            if result != 258:
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            dll.CloseHandle(h)
        time.sleep(1)


def fit_rows(row, init, synthetic, samples):
    logits = row["selected"] + row["h"] @ init[:-1] + init[-1]
    norm = np.logaddexp(row["other"], np.logaddexp.reduce(logits, axis=-1))
    emit = row["emitted"].copy()
    for u, k in row["mapping"]:
        emit[:, u] = logits[:, u, k]
    _, p0, p1 = alignment(row["blank"]-norm, emit-norm[:, :-1])
    target = row["target"]
    is_music = len(target) == 2 and target[1] == TARGET[1]
    for k, u in [(1, 1), (2, 0), (0, 0)]:
        if k == 1 and target[0] not in TARGET[[0,2]]:
            continue
        # Expected emission context under the current model, even for an
        # incorrect candidate. An additional aligned feature anchors positives.
        weight = (p0[:, u]+p1[:, u]) * np.exp(logits[:, u, k]-norm[:, u])
        x = np.average(row["h"][:, u], axis=0, weights=weight)
        if k == 1:
            goal = -1.7 if synthetic else (1.35 if is_music else -.45)
        elif target[u] == TARGET[k]:
            goal = .9 if is_music and not synthetic else 0.
        else:
            goal = -.6 if synthetic else -.1
        samples[k].append((x, goal))
        if goal > 0:
            samples[k].append((np.average(row["h"][:, u], axis=0, weights=p1[:, u]), goal))


def ridge(samples, radius, scale):
    delta = np.zeros((513, 3))
    raw = np.zeros_like(delta)
    rng = np.random.default_rng(9001)
    for k, data in enumerate(samples):
        x, y = map(np.asarray, zip(*data))
        a = np.linalg.solve(x.T @ x + 128*np.eye(512), x.T @ y)
        a *= radius/scale
        raw[:-1, k] = a
        delta[:-1, k] = min((np.floor(a+rng.random(a.shape)) for _ in range(128)),
                             key=lambda q: np.linalg.norm(x @ (a-q)))
    return raw, delta


def mean(rows, state):
    values = []
    for i, row in enumerate(rows):
        if i % 32 == 0:
            yield_to_emulator()
        values.append(loss(row, state)[0])
    return np.mean(values)


def run(lab):
    yield_to_emulator()
    dest = (lab/"research-r4-v5").resolve()
    if dest.parent != lab or dest.is_relative_to(REPO):
        raise ValueError("External Lab required")
    dest.mkdir(exist_ok=True)
    _, model, _, v3, scale, init, train, dev, contrast = inputs(lab)
    source = lab/"research-r4-v4/candidate-v4c.onnx"
    if sha(source) != V4C:
        raise ValueError("Expected V4c")
    net = onnx.load(source, load_external_data=False)
    data = arrays(net)
    w = data[WEIGHT][:, TARGET].astype(float)
    init[:-1] += (w-v3[WEIGHT][:, TARGET])*scale
    samples = [[], [], []]
    for rows, synthetic in ((train, False), (contrast, True)):
        for i, row in enumerate(rows):
            if i%32 == 0:
                yield_to_emulator()
            fit_rows(row, init, synthetic, samples)
    grid, trial = [], {}
    for radius in (0, .5, 1., 1.5):
        continuous, delta = ridge(samples, radius, scale)
        current = init + delta * scale
        trial[radius] = delta
        grid.append((radius, np.count_nonzero(delta), mean(dev, init+continuous*scale),
                     mean(dev, current), mean(contrast, current), mean(train, current)))
        print(grid[-1], flush=True)
    chosen = min((r for r in grid if r[4] <= grid[0][4] and r[5] <= grid[0][5]), key=lambda r:r[3])
    if not chosen[0]:
        raise ValueError("No safe improvement on development lattice")
    w += trial[chosen[0]][:-1]
    if np.max(np.abs(w)) > 127:
        raise ValueError("Outside INT8")
    data[WEIGHT][:,TARGET] = w.astype(np.int8)
    for arr in net.graph.initializer:
        if arr.name == WEIGHT:
            arr.CopyFrom(onnx.numpy_helper.from_array(data[WEIGHT], name=WEIGHT))
    output = dest/"candidate-v5.onnx"
    payload = net.SerializeToString()
    pin = hashlib.sha256(payload).hexdigest()
    if not output.exists():
        with output.open("xb") as f:
            f.write(payload)
    if sha(output) != pin:
        raise ValueError("Candidate changed")
    print("selected", chosen[0], check_export(model/"r4-joiner.onnx", output), pin)
    report = dest/"training.csv"
    if not report.exists():
        with report.open("x", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["radius","changes","devContinuous","devInt8","contrastInt8","trainInt8"])
            writer.writerows(grid)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    run(cli.parse_args().lab.resolve())
