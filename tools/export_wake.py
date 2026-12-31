"""Export the temporal classifier only. The audio, TTS and dual ASR gates remain mandatory."""
import argparse
import csv
import hashlib
from pathlib import Path
import sys
import zipfile

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

from m1_wake.temporal import spectrum, normalize, network, STRIDE, STEPS, FEATURES, weights


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def export(params):
    mu, sd, *p = params
    shapes = [(FEATURES,), (FEATURES,)] + [a.shape for a in weights(np.random.default_rng(1))]
    if (shapes != [a.shape for a in params] or np.any(sd <= 0)
            or any(a.dtype != np.float32 or not np.isfinite(a).all() for a in params)):
        raise ValueError("Invalid parameters")
    nodes, constants = [], []

    def const(value, dtype=np.float32):
        name = f"c{len(constants)}"
        constants.append(numpy_helper.from_array(np.asarray(value, dtype=dtype), name=name))
        return name

    def op(kind, *inputs, **attrs):
        name = f"n{len(nodes)}"
        nodes.append(helper.make_node(kind, inputs, [name], **attrs))
        return name

    # Input is unnormalized mel power, not log mel or an audio waveform.
    nodes.append(helper.make_node("TopK", ["mel", const([11], np.int64)], ["small", "idx"],
                                  axis=1, largest=0, sorted=1))
    floor = op("Gather", "small", const([10], np.int64), axis=1)
    peak = op("ReduceMax", "mel", axes=[1, 2], keepdims=1)
    eps = op("Add", op("Mul", peak, const(1e-5)), const(1e-10))
    strength = op("Log", op("Add", const(1.), op("Div", "mel", op("Add", floor, eps))))
    rms = op("Sqrt", op("ReduceMean", op("Mul", strength, strength), axes=[2], keepdims=1))
    x = op("Div", op("Sub", op("Div", strength, op("Max", rms, const(1.))), const(mu)), const(sd))
    x = op("Transpose", x, perm=[0, 2, 1])
    for i, stride in enumerate((2, 1, 2, 1)):
        w = p[2*i]
        kernel = w.reshape(3, -1, w.shape[1]).transpose(2, 1, 0)
        z = op("Conv", x, const(kernel), const(p[2*i+1]), pads=[1, 1], strides=[stride])
        x = op("Relu", op("Add", z, x) if stride == 1 else z)
    x = op("Flatten", op("Transpose", x, perm=[0, 2, 1]), axis=1)
    x = op("Relu", op("Gemm", x, const(p[8]), const(p[9])))
    y = op("Softmax", op("Gemm", x, const(p[10]), const(p[11])), axis=1)
    graph = helper.make_graph(nodes, "drive-wake", [
        helper.make_tensor_value_info("mel", TensorProto.FLOAT, ["batch", STEPS, FEATURES])
    ], [helper.make_tensor_value_info(y, TensorProto.FLOAT, ["batch", 3])], constants)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=9)
    onnx.checker.check_model(model)
    return model.SerializeToString()


def verify(engine, params, windows):
    mu, sd, *p = params
    worst = 0.
    for start in range(0, len(windows), 128):
        x = np.ascontiguousarray(windows[start:start+128], dtype=np.float32)
        ref = network((normalize(x)-mu)/sd, p)[0]
        got, = engine.run(None, {"mel": x})
        np.testing.assert_allclose(got, ref, atol=2e-5, rtol=0, equal_nan=False)
        if not np.array_equal(got[:, 0] >= .97, ref[:, 0] >= .97):
            raise ValueError("Changed proposal at fixed threshold")
        worst = max(worst, float(np.max(np.abs(got-ref))))
    return len(windows), worst


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    root = args.lab.resolve()
    folder = (root/"research-wake").resolve()
    repo = Path(__file__).resolve().parents[1]
    if root.is_relative_to(repo) or folder.parent != root:
        parser.error("External lab required")
    path = folder/"temporal.npz"
    if digest(path) != args.sha256.lower():
        parser.error("Unexpected source model")
    with np.load(path, allow_pickle=False) as f:
        params = [f[f"arr_{i}"] for i in range(len(f.files))]
    data = export(params)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    engine = ort.InferenceSession(data, opts, providers=["CPUExecutionProvider"])
    verify(engine, params, np.zeros((1, STEPS, FEATURES), dtype="f"))
    rows = []
    with (repo/"emulator/M1-stream-r-human.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            source = root/"stream"/(row["block"]+".zip")
            if digest(source) != row["inputSha"].lower():
                raise ValueError("Changed input")
            with zipfile.ZipFile(source) as z:
                x = np.frombuffer(z.read("audio.pcm"), "<i2").astype("f") / 32768
            windows = np.lib.stride_tricks.sliding_window_view(spectrum(x), STEPS, axis=0)
            count, worst = verify(engine, params, windows[::STRIDE].swapaxes(1, 2))
            rows.append([row["block"], count, worst, row["inputSha"]])
    if {r[0] for r in rows} != {"human", "humannoise", "humanother", "humanothernoise"}:
        raise ValueError("Incomplete real speech set")
    target = folder/"temporal.onnx"
    if not target.exists():
        with target.open("xb") as out:
            out.write(data)
    if target.read_bytes() != data:
        raise FileExistsError("Different ONNX already present")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["block", "windows", "maxAbsError", "inputSha", "onnxSha", "bytes", "runtime"])
    for row in rows:
        writer.writerow([*row, digest(target), len(data), ort.__version__])


if __name__ == "__main__":
    main()
