"""Pair the two staged ONSET streams, scoring after both have finished."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unicodedata
from unittest.mock import patch as override
import zipfile
import desktop
from aligned_pc import HERE,DEV,REPO,DUAL,compile_runner,digest,recognizer,align,stream,patch,lead
from stage_retry import retry
from stage_context import extend
import numpy as np
import sherpa_onnx


def replay(cmd,root,block,rec,trial,cache):
    def fresh():
        config=sherpa_onnx.VadModelConfig()
        config.silero_vad.model=str(root/"silero.onnx")
        config.silero_vad.min_silence_duration=.45
        config.silero_vad.min_speech_duration=.15
        return sherpa_onnx.VoiceActivityDetector(config,buffer_size_in_seconds=30)
    vad=fresh()
    calls=0
    with subprocess.Popen([*cmd,root,block,str(int(trial))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          creationflags=desktop.LOW) as job:
        try:
            while True:
                kind,=struct.unpack(">i",job.stdout.read(4))
                if kind==0:
                    report=dict(s.split("=") for s in job.stdout.read().decode().split())
                    if job.wait():
                        raise RuntimeError("Kotlin failed")
                    return report,calls
                size,=struct.unpack(">i",job.stdout.read(4))
                if kind not in (1,2,3) or not 0<=size<=68211:
                    raise ValueError("Unexpected acoustic window")
                x=np.frombuffer(job.stdout.read(size*4),"<f4")
                if kind==1:
                    calls+=1
                    key=hashlib.sha256(x).digest()
                    if key not in cache:
                        s=rec.create_stream()
                        s.accept_waveform(16000,x)
                        rec.decode_stream(s)
                        words=re.findall(r"[^\W_]+",unicodedata.normalize("NFC",s.result.text.lower()))
                        cache[key]=min(len(words),4) if words[:3]==["trợ","lý","ơi"] else 0
                    reply=cache[key]
                elif kind==2:
                    vad.accept_waveform(x)
                    while not vad.empty():
                        vad.pop()
                    reply=int(vad.is_speech_detected())
                else:
                    vad=fresh()
                    reply=0
                job.stdin.write(bytes([reply]))
                job.stdin.flush()
        finally:
            if job.poll() is None:
                job.kill()


def compile_pair(folder):
    src=(HERE/"Desktop.kt").read_text(encoding="utf8")
    src=src.replace("val lab = File(args[0])",'val lab = File(args[0])\n    trialMode = args[2] == "1"')
    (folder/"Desktop.kt").write_text(src+'\ninternal var trialMode = false\n',encoding="utf8")
    (folder/"HybridWake.kt").write_text(align((HERE/"HybridWake.kt").read_text(encoding="utf8")),encoding="utf8")
    def paired(body):
        src=extend(retry(lead(stream(patch(body)))),"trialMode")
        return src.replace('" delayedStarts=', '" slots=${hitSlots.joinToString(",")} delayedStarts=')
    with override.object(desktop,"HERE",folder),override.object(desktop,"patch",paired):
        return compile_runner(folder,True)


def run(root,blocks):
    work=root/"research-wake-v7"
    if root.is_relative_to(REPO) or work.resolve().parent!=root or len(set(blocks))!=len(blocks):
        raise ValueError("External Lab and unique blocks required")
    work.mkdir(exist_ok=True)
    for name,sha in [("silero.onnx","2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f"),
                     ("prefix/wake-prefix.f32","f9bb01bc7a85f1a7bb888a854711abfd54ac3ace543115e77f320c59e151e878"),
                     ("research-wake-v2/consensus.f32",DUAL)]:
        if digest(root/name)!=sha:
            raise ValueError("Changed assets")
    refs={}
    for group in ("humandev","human","stress","all","loud","loud2"):
        with (REPO/f"emulator/M1-stream-r-{group}.csv").open(encoding="utf-8-sig") as f:
            refs.update({r["block"]:r for r in csv.DictReader(f)})
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        cmd=compile_pair(Path(tmp))
        rec=recognizer(root)
        for k in blocks:
            row=refs[k]
            source=root/f"stream/{k}.zip"
            if digest(source)!=row["inputSha"].lower():
                raise ValueError("Changed stream")
            cache={}
            before,bcount=replay(cmd,root,k,rec,False,cache)
            after,acount=replay(cmd,root,k,rec,True,cache)
            if k.startswith("human"):
                with zipfile.ZipFile(source) as z:
                    marks=set(np.flatnonzero(np.frombuffer(z.read("slots.bin"),"u1")))
            elif k=="self":
                marks=set(range(1,100,2))
            elif k in ("near","stress","bed") or k.startswith("negative"):
                marks=set()
            else:
                marks=set(range(100))
            def matched(r):
                return {int(i) for i in r["slots"].split(",") if i} & marks
            a,b=matched(before),matched(after)
            yield dict(block=k,expected=len(marks),before=len(a),after=len(b),gained=len(b-a),lost=len(a-b),
                       beforeFalse=int(before["verified"])-len(a),afterFalse=int(after["verified"])-len(b),
                       oldCalls=bcount,calls=acount,slowCalls=after["slowCalls"],slowHits=after["slowHits"],
                       delayedStarts=after["delayedStarts"],delayedChecks=after["delayedChecks"],
                       oldLoads=before["loads"],loads=after["loads"],inputSha=row["inputSha"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("blocks",nargs="*")
    args=cli.parse_args()
    if os.name=="nt":
        desktop.LOW=subprocess.IDLE_PRIORITY_CLASS
    writer=None
    failed=False
    for row in run(args.lab.resolve(),args.blocks or DEV):
        if not writer:
            writer=csv.DictWriter(sys.stdout,row,lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
        failed |= bool(row["afterFalse"] or row["lost"])
    if failed:
        sys.exit("Unexpected wake or regression")
