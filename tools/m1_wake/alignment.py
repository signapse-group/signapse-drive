"""Paired dev-only study of proposal alignment on the existing temporal CNNs."""
from worker_priority import configure
configure()
import ctypes
import os
if os.name == "nt":
    kernel = ctypes.WinDLL("kernel32")
    handle = ctypes.c_void_p(-1)
    core = int(os.environ.get("M1_WAKE_CPU", min(6, (os.cpu_count() or 1)-1)))
    if core < 0 or not kernel.SetPriorityClass(handle, 0x40) or not kernel.SetProcessAffinityMask(handle, ctypes.c_size_t(1 << core)):
        raise OSError("Cannot lower priority or limit CPU")
import argparse
import csv
from functools import lru_cache
from pathlib import Path
import sys
import zipfile
import numpy as np
from screen import REPO, digest, quiet_entry, STEP, scores, recognizer, confirm

DUAL = "c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502"

def models(root):
    pin = root/"research-wake-v2/consensus.f32"
    if digest(pin) != DUAL:
        raise ValueError("Changed model")
    with np.load(root/"research-wake/temporal.npz", allow_pickle=False) as net:
        shapes = [net[k].shape for k in net.files]
    raw = np.frombuffer(pin.read_bytes(), "<f4").reshape(2, -1)
    if sum(np.prod(s) for s in shapes) != raw.shape[1]:
        raise ValueError("Invalid model layout")
    return [[w.reshape(s) for w, s in zip(np.split(row, np.cumsum([np.prod(s) for s in shapes])[:-1]), shapes)] for row in raw]

def proposals(x, teacher, student, alignment):
    next_at = 0
    for k in np.flatnonzero(teacher >= .97):
        if k+3 >= len(teacher):
            break
        onset = int(k + np.argmax(teacher[k:k+4])) * STEP + 4800
        if onset < next_at or onset + 28000 > len(x):
            continue
        next_at = onset+16000
        if teacher[k+1] < .97 or not quiet_entry(x, onset):
            continue
        next_at = onset+28000
        if any(min(teacher[i], teacher[i+1], student[i], student[i+1]) >= .97
               for i in range(k, k+alignment)):
            yield onset

def pilot(root, rec):
    student, teacher = models(root)
    with (REPO/"emulator/M1-stream-r-humandev.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            key = row["block"]
            file = root/"stream"/f"{key}.zip"
            if not key.startswith("humandev") or digest(file) != row["inputSha"].lower():
                raise ValueError(key)
            with zipfile.ZipFile(file) as z:
                x = np.frombuffer(z.read("audio.pcm"), "<i2").astype("f") / 32768
                p, q = [np.fromiter(scores(x, w), dtype="f") for w in (teacher, student)]
                @lru_cache(None)
                def decode(at):
                    start = max(0, at-24000)
                    if not confirm(rec,x[start:at+24800]):
                        return 0
                    return 2 if confirm(rec,x[start:at+28000]) else 1

                candidates = {v: list(proposals(x,p,q,v)) for v in [1,3]}
                events = {v:[k//64000 for k in a if decode(k)==2] for v,a in candidates.items()}
                marks = set(np.flatnonzero(np.frombuffer(z.read("slots.bin"), "u1")))
                for v, a in candidates.items():
                    hits = len(set(events[v]) & marks)
                    yield dict(block=key, align=v, expected=len(marks), checks=len(a),
                               rechecks=sum(decode(k)>0 for k in a), hits=hits,
                               false=len(events[v])-hits,inputSha=row["inputSha"])

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    lab = cli.parse_args().lab.resolve()
    if lab.is_relative_to(REPO):
        cli.error("Use private Lab")
    writer = None
    for row in pilot(lab, recognizer(lab)):
        if writer is None:
            writer = csv.DictWriter(sys.stdout,row,lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
