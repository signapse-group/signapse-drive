"""Preselected conservative variant: half of V2, rounded to the original INT8 grid."""
import argparse
from pathlib import Path
from adapt import TARGET, paths, sha
from train import check_export
import numpy as np
import onnx

V2 = "c4aca91ad4d14ffa630bdc3883ab709bd429d037ac1d46f697a617f35c6eb17a"


def limit(work, model):
    src = model / "r4-joiner.onnx"
    tuned = work / "candidate-contrast.onnx"
    dest = work / "candidate-half.onnx"
    if sha(tuned) != V2:
        raise ValueError("Check V2 pin before applying a trust region")
    check_export(src, tuned)
    net = onnx.load(src, load_external_data=False)
    v2 = onnx.load(tuned, load_external_data=False)
    for x, y in zip(net.graph.initializer, v2.graph.initializer, strict=True):
        if x.name not in ("output_linear.weight_quantized", "output_linear.bias"):
            continue
        row = onnx.numpy_helper.to_array(x).copy()
        delta = (onnx.numpy_helper.to_array(y).astype(float)-row) * .5
        if x.name.endswith("_quantized"):
            delta = np.rint(delta)
        row[..., TARGET] = row[..., TARGET] + delta[..., TARGET]
        x.CopyFrom(onnx.numpy_helper.from_array(row, name=x.name))
    with dest.open("xb") as f:
        f.write(net.SerializeToString())
    print(check_export(src, dest), sha(dest))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    limit(*paths(cli.parse_args().lab))
