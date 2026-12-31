"""Serialize the pinned VI graph for Android file-backed ORT sessions, outside Git."""
from pathlib import Path
import hashlib
import os
import sys
import tempfile
import ctypes
import onnxruntime as ort

SOURCE = "6d1cdfc4095c74ec87a656b1c808c23f5c3917f1e9ad4b9e3be5aa36044ab887"


def pin(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def generate(root,layout=False):
    if os.name == "nt":
        dll = ctypes.WinDLL("kernel32")
        if not dll.SetPriorityClass(ctypes.c_void_p(-1),0x40):
            raise OSError("Cannot set priority")
    folder = (root/("research-memory-v8" if layout else "research-memory-v7")).resolve()
    if (root.is_relative_to(Path(__file__).resolve().parents[2]) or folder.parent != root
            or ort.__version__ != "1.28.0" or pin(root/"extended.onnx") != SOURCE):
        raise ValueError("Use an external Lab and the original VI Extended model")
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        name = "layout.ort" if layout else "wake.ort"
        target = folder/name
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = opt.inter_op_num_threads = 1
        opt.enable_cpu_mem_arena = False
        opt.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
        if layout:
            # AVX x86_64 experiment only. Do not distribute to ARM devices.
            opt.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            opt.add_session_config_entry("session.disable_prepacking","1")
        else:
            opt.add_session_config_entry("session.save_model_format","ORT")
        opt.optimized_model_filepath = str(Path(tmp)/name)
        engine = ort.InferenceSession(str(root/"extended.onnx"), opt, providers=["CPUExecutionProvider"])
        del engine
        scratch = Path(tmp)/name
        # Serialization order may vary. Never overwrite the measured artifact.
        if not target.exists():
            scratch.rename(target)
        else:
            print("Regenerated",pin(scratch))
        print("Installed",pin(target),target.stat().st_size)


if __name__=="__main__":
    generate(Path(sys.argv[1]).resolve(),sys.argv[2:]==["--layout"])
