"""Prepare a local emulator-only Zipformer encoder from the pinned INT8 model."""
import hashlib
from pathlib import Path
import sys

import onnxruntime as ort


def main(lab: Path, cabin=False, save_ort=False):
    repo = Path(__file__).resolve().parents[1]
    if lab.is_relative_to(repo) or ort.__version__ != "1.28.0":
        raise ValueError("Use an external lab directory and onnxruntime==1.28.0")
    source = (lab / "cabin-r4/r4-encoder.onnx" if cabin else
              lab / "sherpa-onnx-zipformer-vi-int8-2025-04-20/encoder-epoch-12-avg-8.int8.onnx")
    pins = (repo / "app/src/main/assets" / ("r4.sha256" if cabin else "models.sha256")).read_text().splitlines()
    with source.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if f"{digest}  {source.name}" not in pins:
        raise ValueError("Unexpected encoder")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
    output = lab / ("r4-extended.onnx" if cabin else "extended.onnx")
    if save_ort:
        output = lab / "r4.ort"
        options.add_session_config_entry("session.save_model_format", "ORT")
    temp = output.with_suffix(".tmp" + output.suffix)
    options.optimized_model_filepath = str(temp)
    ort.InferenceSession(str(source), options, providers=["CPUExecutionProvider"])
    temp.replace(output)
    with output.open("rb") as f:
        print(output.name, hashlib.file_digest(f, "sha256").hexdigest())


if __name__ == "__main__":
    if sys.argv[2:] not in ([], ["--cabin"], ["--cabin", "--ort"]):
        raise ValueError("Expected LAB [--cabin [--ort]]")
    main(Path(sys.argv[1]).resolve(), "--cabin" in sys.argv[2:], "--ort" in sys.argv[2:])
