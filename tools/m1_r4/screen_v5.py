"""Aggregate PC screen, same batch and Sherpa settings as evaluate.py --extended --acoustic."""
from adapt import paths, sha, REPO
from v5 import yield_to_emulator
import sys
sys.path.insert(0, str(REPO/"tools"/"m1_r4"))
from evaluate import batch, verify_inputs, support_fn, words, errors
import argparse
import csv
from pathlib import Path
import numpy as np
import sherpa_onnx

V5 = "3bb3392f076a1f4a0b24339d84bf999d672d68cd1acbaa2cefd93e1bdbc950f2"
V4C = "8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34"
DEV = ["vkyc/dev", "challenge-noise/eval", "pairs/eval", "pairs-noise/eval", "negative/eval",
       "negative-noise/eval", "challenge/eval"]
HELD = [f"vkyc/{name}{i}" for name in ("off", "test", "unseen", "noise")
        for i in range(1, 3 if name == "off" else 4)]


def screen(lab, groups, variant):
    _, model = paths(lab)
    yield_to_emulator()
    verify_inputs(lab, groups)
    support = support_fn(lab)
    encoder = lab/"r4-extended.onnx"
    pin = {"v5": V5, "v4c": V4C}[variant]
    joiner = lab/("research-r4-v5" if variant == "v5" else "research-r4-v4")/f"candidate-{variant}.onnx"
    if (sha(joiner) != pin or
            sha(encoder) != "349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734" or
            sherpa_onnx.__version__ != "1.13.8"):
        raise ValueError("Check pins")
    engine = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(encoder), decoder=str(model/"r4-decoder.onnx"),
        joiner=str(joiner), tokens=str(model/"tokens.txt"), num_threads=1,
        decoding_method="modified_beam_search", max_active_paths=16)
    targets = ("mở nhạc", "tắt nhạc", "dừng nhạc")
    labels = dict(zip(targets, ("play", "stop", "pause")))
    for key in groups:
        rows = {}
        for ref, x in batch(lab, key):
            yield_to_emulator()
            stream = engine.create_stream()
            stream.accept_waveform(16000, np.pad(x, (1600 if len(x) <= 32000 else 0, 0)))
            engine.decode_stream(stream)
            hypothesis = words(stream.result.text)
            value = " ".join(hypothesis)
            group = labels.get(" ".join(ref), "other")
            supported = value in targets[:2] and .8 <= support(x)[targets.index(value)] <= 1.
            row = rows.setdefault(group, dict.fromkeys(
                "cases words trialErrors after trialMusicError correctSupportedAfter otherSupportedAfter verb noun missing".split(), 0))
            row["cases"] += 1
            row["words"] += len(ref)
            row["trialErrors"] += errors(ref, hypothesis)
            row["after"] += hypothesis == ref
            row["trialMusicError"] += hypothesis != ref and value in targets
            row["correctSupportedAfter"] += int(supported and hypothesis == ref)
            row["otherSupportedAfter"] += int(supported and hypothesis != ref)
            if group != "other":
                row["verb"] += ref[0] not in hypothesis
                row["noun"] += ref[1] not in hypothesis
                row["missing"] += len(hypothesis) < len(ref)
        for group, row in sorted(rows.items()):
            yield dict(batch=key, group=group, **row, candidateSha=pin)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--held", action="store_true")
    cli.add_argument("--variant", choices=["v5", "v4c"], default="v5")
    args = cli.parse_args()
    writer = None
    for row in screen(args.lab.resolve(), HELD if args.held else DEV, args.variant):
        if writer is None:
            writer = csv.DictWriter(sys.stdout, row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()

