"""Split VI Extended ONNX constants into an aligned external file without changing operators."""
from pathlib import Path
import sys
import tempfile
import os
import ctypes
from export_mapped import pin,SOURCE
import onnx
from onnx.external_data_helper import set_external_data


def split(root):
    if os.name == "nt" and not ctypes.WinDLL("kernel32").SetPriorityClass(ctypes.c_void_p(-1),0x40):
        raise OSError("CPU priority unavailable")
    src=root/"extended.onnx"
    folder=(root/"research-memory-v7").resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[2]) or folder.parent!=root or pin(src)!=SOURCE:
        raise ValueError("Unexpected source")
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as d:
        graph=Path(d)/"wake.onnx"
        raw=Path(d)/"wake.bin"
        model=onnx.load(src,load_external_data=False)
        with raw.open("xb") as f:
            for tensor in model.graph.initializer:
                if len(tensor.raw_data)<4096:
                    continue
                f.write(bytes((-f.tell())%4096))
                set_external_data(tensor,raw.name,offset=f.tell(),length=len(tensor.raw_data))
                f.write(tensor.raw_data)
                tensor.ClearField("raw_data")
        graph.write_bytes(model.SerializeToString())
        del model
        onnx.checker.check_model(str(graph))
        if onnx.load(graph).SerializeToString()!=src.read_bytes():
            restored=onnx.load(graph)
            for t in restored.graph.initializer:
                if t.data_location==onnx.TensorProto.DEFAULT and t.HasField("data_location"):
                    t.ClearField("data_location")
            if restored.SerializeToString()!=src.read_bytes():
                raise ValueError("Changed model")
        for file in (graph,raw):
            out=folder/file.name
            if out.exists() and pin(out)!=pin(file):
                raise ValueError("Changed export")
            if not out.exists():
                file.rename(out)
            print(out.name,pin(out),out.stat().st_size)


if __name__=="__main__":
    split(Path(sys.argv[1]).resolve())
