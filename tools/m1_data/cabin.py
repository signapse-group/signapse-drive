"""Paired PC ASR replay only. VKYC development speech plus a real TCAR bed."""
from fosd import ROOT, load, sha, yield_to_emulator, V6, V5, words, errors
from evaluate import batch, verify_inputs, support_fn
from tcar import CHANNEL
from pathlib import Path
import argparse
import csv
import hashlib
import sys
import numpy as np
import soundfile as sf

BATCH = "vkyc/dev"
LABELS = ("mở nhạc","tắt nhạc","dừng nhạc")


def replay(root, variant):
    folder = root/"research-data-v8"
    if root.is_relative_to(ROOT) or folder.resolve().parent != root:
        raise ValueError("Private Lab only")
    yield_to_emulator()
    verify_inputs(root,[BATCH])
    track = folder/"tcar.wav"
    if sha(track) != CHANNEL:
        raise ValueError("Unexpected TCAR channel")
    bed, rate = sf.read(track, dtype="float32")
    if rate!=16000 or bed.shape!=(4800064,):
        raise ValueError("Expected original TCAR/ch01")
    support = support_fn(root)
    engine = load(root,variant)
    counts = {}
    cursor = 0
    signature = hashlib.sha256()
    for ref, clean in batch(root,BATCH):
        if cursor + len(clean) > len(bed):
            raise ValueError("No background reuse within a replay")
        noise = bed[cursor:cursor+len(clean)]
        cursor += len(clean)
        noise = noise * (np.linalg.norm(clean)/np.linalg.norm(noise)/np.sqrt(10.))
        mixed = clean + noise
        mixed = (mixed/max(1.,float(abs(mixed).max()))).astype("f")
        if not np.isfinite(mixed).all():
            raise ValueError("Non-finite mixture")
        truth = " ".join(ref)
        group = {LABELS[0]:"play",LABELS[1]:"stop"}.get(truth,"other")
        for mode, signal in (("original",clean),("tcar10",mixed)):
            yield_to_emulator()
            signature.update(hashlib.sha256(signal.astype("<f4").tobytes()).digest())
            stream=engine.create_stream()
            stream.accept_waveform(16000,np.pad(signal,(1600 if len(signal)<=32000 else 0,0)))
            engine.decode_stream(stream)
            got = words(stream.result.text)
            value = " ".join(got)
            hit = value in LABELS[:2] and support(signal)[LABELS.index(value)]>=.8
            r=counts.setdefault((mode,group),dict.fromkeys(
                "cases samples words errors exact exactSupported musicError wrongSupported".split(),0))
            r["cases"] += 1
            r["samples"] += len(signal)
            r["words"] += len(ref)
            r["errors"] += errors(ref,got)
            r["exact"] += int(ref==got)
            r["exactSupported"] += int(hit and ref==got)
            r["musicError"] += int(value in LABELS and ref!=got)
            r["wrongSupported"] += int(hit and ref!=got)
    for (mode,group), data in sorted(counts.items()):
        yield dict(model=variant,mode=mode,group=group,**data,
                   inputSha=signature.hexdigest(),joinerSha=V6 if variant=="V6" else V5)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("--variant",choices=["V5","V6"],default="V6")
    args=cli.parse_args()
    rows=list(replay(args.lab.resolve(),args.variant))
    out=csv.DictWriter(sys.stdout,list(rows[0]),lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    if any(r["wrongSupported"] for r in rows):
        raise SystemExit("Unexpected acoustic support")
