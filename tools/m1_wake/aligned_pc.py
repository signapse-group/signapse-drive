"""Actual Kotlin and ASR replay, paired dev comparison first. Changes no private snapshots."""
import argparse
import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch as override

from desktop import REPO, HERE, digest, recognizer, compile_runner, evaluate
import desktop
from alignment import DUAL
from stage_aligned import align, stream
from stage_hybrid import patch
from stage_lead import lead

DEV = ("humandev", "humandevnoise", "humandevother", "humandevothernoise")
SAFETY = ("stress", "near", "self", "bed")


def run(lab, mode, blocks):
    source = lab/"research-wake-v3"
    if lab.is_relative_to(REPO) or source.resolve().parent != lab:
        raise ValueError("External Lab required")
    source.mkdir(exist_ok=True)
    for name, sha in [
        ("silero.onnx", "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f"),
        ("prefix/wake-prefix.f32", "f9bb01bc7a85f1a7bb888a854711abfd54ac3ace543115e77f320c59e151e878"),
        ("research-wake-v2/consensus.f32", DUAL),
    ]:
        if digest(lab/name) != sha:
            raise ValueError("Asset mismatch")
    rows = {}
    for group in ("humandev","human","stress","all","loud","loud2"):
        with (REPO/f"emulator/M1-stream-r-{group}.csv").open(encoding="utf-8-sig") as f:
            rows.update({r["block"]: r for r in csv.DictReader(f)})
    with tempfile.TemporaryDirectory(dir=source) as temp:
        folder = Path(temp)
        shutil.copyfile(HERE/"Desktop.kt", folder/"Desktop.kt")
        src = (HERE/"HybridWake.kt").read_text(encoding="utf8")
        if mode in ("aligned", "lead"):
            src = align(src)
        (folder/"HybridWake.kt").write_text(src,encoding="utf8")
        def stage(body):
            base = patch(body)
            staged = stream(base) if mode in ("aligned", "lead") else base
            if mode == "lead":
                staged = lead(staged)
            return staged.replace("var verified = 0", "var verified = 0\n    var dtwSingle = 0").replace(
                "if (fromOnset) onsetConfirmed++", "if (fromOnset) onsetConfirmed++ else if (!extending) dtwSingle++"
            ).replace('" onsetCandidates=', '" dtwSingle=$dtwSingle onsetCandidates=')
        with override.object(desktop,"HERE",folder), override.object(desktop,"patch",stage):
            cmd = compile_runner(folder, True)
        rec = recognizer(lab)
        for k in blocks:
            old = rows[k]
            if digest(lab/f"stream/{k}.zip") != old["inputSha"].lower():
                raise ValueError("Changed stream")
            calls = 0
            class Count:
                def create_stream(self):
                    return rec.create_stream()
                def decode_stream(self, s):
                    nonlocal calls
                    calls += 1
                    rec.decode_stream(s)
            r = evaluate(cmd,lab,k,Count())
            hits = int(r.get("matchedSlots", r["hitSlots"])) - int(r["playbackHits"])
            if k.startswith("negative") or k in ("near","stress","bed"):
                hits = 0
            yield dict(block=k, mode=mode, hits=hits, false=int(r["verified"])-hits,
                       asrCalls=calls, loads=r["loads"], cnnChecks=r["temporalAsr"], cnnHits=r["temporalHits"],
                       skips=r.get("duplicateSkips",0), onsetHits=r["onsetConfirmed"], dtwSingle=r["dtwSingle"],
                       rechecks=r["rechecks"], inputSha=old["inputSha"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--mode",choices=("baseline","aligned","lead","paired"),default="paired")
    cli.add_argument("--blocks", nargs="+")
    args = cli.parse_args()
    writer = None
    failed = False
    if os.name == "nt":
        desktop.LOW = subprocess.IDLE_PRIORITY_CLASS
    for mode in (["aligned","baseline"] if args.mode=="paired" else [args.mode]):
        for row in run(args.lab.resolve(),mode,args.blocks or (DEV + SAFETY)):
            if not writer:
                writer = csv.DictWriter(sys.stdout,row,lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            sys.stdout.flush()
            failed |= bool(row["false"])
    if failed:
        sys.exit("Reject candidate: unexpected activation")

