"""V7 ONSET exactly, with a pin-checked private alternative VI joiner."""
from context_pc import (REPO, DUAL, DEV, desktop, compile_pair, recognizer, replay, digest,
                        subprocess, tempfile, np, csv, zipfile, sherpa_onnx)
import argparse
import gc
import os
from pathlib import Path
import sys
from unittest.mock import patch

PIN="e2413995a410476e71644460e9886ca012c55304fdac222908815e9c0fe0a60e"
NAME="joiner-epoch-12-avg-8.int8.onnx"


def model(root,base):
    if base:
        return recognizer(root)
    path=root/"research-wake-v8"/NAME
    if digest(path)!=PIN:
        raise ValueError("Unexpected VI candidate")
    orig=sherpa_onnx.OfflineRecognizer.from_transducer
    def new(**kwargs):
        kwargs["joiner"]=str(path)
        return orig(**kwargs)
    with patch.object(sherpa_onnx.OfflineRecognizer,"from_transducer",new):
        return recognizer(root)


def evaluate(root,modes):
    work=root/"research-wake-v8"
    if root.is_relative_to(REPO) or work.resolve().parent!=root:
        raise ValueError("External Lab required")
    for name,sha in [("silero.onnx","2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f"),
                     ("prefix/wake-prefix.f32","f9bb01bc7a85f1a7bb888a854711abfd54ac3ace543115e77f320c59e151e878"),
                     ("research-wake-v2/consensus.f32",DUAL)]:
        if digest(root/name)!=sha:
            raise ValueError("Changed assets")
    with (REPO/"emulator/M1-stream-r-humandev.csv").open(encoding="utf-8-sig") as f:
        refs={r["block"]:r for r in csv.DictReader(f)}
    if set(refs)!=set(DEV):
        raise ValueError("Unexpected split")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        cmd=compile_pair(Path(tmp))
        trial={}
        for mode in modes:
            rec=model(root,mode=="base")
            for k in ("humandevothernoise","humandevother","humandevnoise","humandev"):
                row=refs[k]
                source=root/f"stream/{k}.zip"
                if digest(source)!=row["inputSha"].lower():
                    raise ValueError("Changed stream")
                r,calls=replay(cmd,root,k,rec,True,{})
                with zipfile.ZipFile(source) as z:
                    marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
                matched={int(i) for i in r["slots"].split(",") if i}&marks
                if len(matched)!=int(r["matchedSlots"]):
                    raise ValueError("Changed scoring")
                if mode=="trial":
                    trial[k]=matched
                yield dict(block=k,mode=mode,expected=len(marks),hits=len(matched),
                           false=int(r["verified"])-len(matched),calls=calls,loads=r["loads"],
                           cnnHits=r["temporalHits"],onsetHits=r["onsetConfirmed"],slowCalls=r["slowCalls"],
                           gainedByTrial=len(trial[k]-matched) if mode=="base" and k in trial else "",
                           lostByTrial=len(matched-trial[k]) if mode=="base" and k in trial else "",
                           inputSha=row["inputSha"])
            del rec
            gc.collect()


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("--mode",choices=["base","trial","paired"],default="paired")
    args=cli.parse_args()
    if os.name=="nt":
        desktop.LOW=subprocess.IDLE_PRIORITY_CLASS
    writer=None
    failed=False
    for row in evaluate(args.lab.resolve(),["trial","base"] if args.mode=="paired" else [args.mode]):
        if not writer:
            writer=csv.DictWriter(sys.stdout,row,lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
        failed |= bool(row["false"] or row["lostByTrial"])
    if failed:
        sys.exit("Unexpected activation or regression")
