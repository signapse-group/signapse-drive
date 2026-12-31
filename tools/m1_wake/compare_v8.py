"""Compare V6 and mapped encoder outputs without any real audio or evaluation labels."""
import csv
import ctypes
import sys
from pathlib import Path
import numpy as np
import onnxruntime as ort
from export_mapped import SOURCE,pin


def compare(root):
    if not ctypes.WinDLL("kernel32").SetPriorityClass(ctypes.c_void_p(-1),0x40):
        raise OSError("Priority")
    path=root/"extended.onnx"
    mapped=root/"research-memory-v7/wake.ort"
    if pin(path)!=SOURCE or pin(mapped)!="a6c4b82b4ce2367ad47d3a3988089cbef7a3e6c7e45d8fd53c03a9b690e98259":
        raise ValueError("Wrong files")
    rng=np.random.default_rng(81)
    probes=[{"x":rng.normal(0,4,(1,n,80)).astype("f"),"x_lens":np.array([n],dtype="int64")} for n in (125,305,325,405)]
    def run(file,level,pack):
        opt=ort.SessionOptions()
        opt.intra_op_num_threads=opt.inter_op_num_threads=1
        opt.enable_cpu_mem_arena=False
        opt.graph_optimization_level=getattr(ort.GraphOptimizationLevel,"ORT_"+level)
        if not pack:
            opt.add_session_config_entry("session.disable_prepacking","1")
        rec=ort.InferenceSession(str(file),opt,providers=["CPUExecutionProvider"])
        return np.concatenate([rec.run(None,x)[0].ravel() for x in probes])
    reference=run(path,"ENABLE_ALL",True)
    for file in (path,mapped,root/"research-memory-v8/layout.ort"):
        for level in ("DISABLE_ALL","ENABLE_EXTENDED","ENABLE_ALL"):
            for pack in (True,False):
                y=run(file,level,pack)
                yield dict(version=ort.__version__,model=file.name,level=level,pack=int(pack),
                           size=len(y),changed=int(np.count_nonzero(reference!=y)),maxDiff=np.max(np.abs(reference-y)))


if __name__=="__main__":
    rows=list(compare(Path(sys.argv[1])))
    w=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
