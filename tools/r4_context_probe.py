"""Single-thread R4 diagnostic. Count substitutions and unsafe proposals without dispatch."""
import argparse
import csv
from collections import Counter
from pathlib import Path
import sys
import zipfile

import numpy as np
import sherpa_onnx

from cabin import sha
from music_verifier import RIVALS
from stream_probe import words

TARGETS = ("mở nhạc", "tắt nhạc", "dừng nhạc")
HINTS = "/".join(dict.fromkeys(TARGETS + RIVALS + (
    "tắt tivi", "mở tivi", "mở cửa", "tắt email", "tắt đèn", "tắt đèn đi",
    "rừng nhạc", "đừng nhạc", "không dừng nhạc", "đừng dừng nhạc"))).upper()
GROUPS = ("vkyc/dev", "pairs/eval", "negative/eval", "challenge/eval",
          "vkyc/off1", "vkyc/off2", "room/pause1", "room/pause2",
          "vkyc/unseen1", "vkyc/unseen2", "vkyc/unseen3",
          "vkyc/noise1", "vkyc/noise2", "vkyc/noise3", "pairs-noise/eval")


def engine(root):
    folder = root / "cabin-r4"
    pins = Path(__file__).resolve().parents[1] / "app/src/main/assets/r4.sha256"
    checks = {folder / name: digest for digest, name in
              (line.split() for line in pins.read_text().splitlines()) if name != "r4-encoder.onnx"}
    checks[root/"r4-extended.onnx"] = "349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734"
    checks[root/"vocab.txt"] = "ab5caba0472665f754bd0991c38186bfee9e6bb692b86b9b15f80b7d70865111"
    if any(sha(path) != digest for path, digest in checks.items()):
        raise ValueError("Unexpected model or vocabulary")
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(root/"r4-extended.onnx"), decoder=str(folder/"r4-decoder.onnx"),
        joiner=str(folder/"r4-joiner.onnx"), tokens=str(folder/"tokens.txt"),
        num_threads=1, decoding_method="modified_beam_search", max_active_paths=16,
        modeling_unit="bpe", bpe_vocab=str(root/"vocab.txt"), hotwords_score=1.5)


def decode(rec, x, hints):
    stream = rec.create_stream(hints)
    stream.accept_waveform(16000, x)
    rec.decode_stream(stream)
    return " ".join(words(stream.result.text))


def run(rec, path):
    counts = Counter()
    with zipfile.ZipFile(path) as z:
        for i in range(len(z.namelist())//2):
            raw = np.frombuffer(z.read(f"{i}.wav")[44:], "<i2").astype("f") / 32768
            ref = " ".join(words(z.read(f"{i}.ref").decode("utf-8-sig")))
            x = np.pad(raw, (1600 if len(raw) <= 32000 else 0, 0))
            a, b = decode(rec, x, None), decode(rec, x, HINTS)
            if ref not in TARGETS:
                counts["other"] += 1
                counts["falsePlain"] += a in TARGETS
                counts["falseBiased"] += b in TARGETS
                counts["newFalse"] += b in TARGETS and a not in TARGETS
                continue
            key = ("play", "off", "pause")[TARGETS.index(ref)]
            counts[key] += 1
            counts[key+"Plain"] += a == ref
            counts[key+"Biased"] += b == ref
            counts["lost"] += a == ref and b != ref
            counts["gained"] += a != ref and b == ref
            counts["wrongTarget"] += b in TARGETS and b != ref
            if a != ref:
                t = a.split()
                if len(t) != 2:
                    counts["length"] += 1
                elif t[1] == ref.split()[1]:
                    counts["verbOnly"] += 1
                elif t[0] == ref.split()[0]:
                    counts["nounOnly"] += 1
                else:
                    counts["both"] += 1
    return counts


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("groups", choices=GROUPS, nargs="+")
    args = cli.parse_args()
    if args.root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        cli.error("Use an external lab folder")
    rec = engine(args.root)
    keys = ("play playPlain playBiased off offPlain offBiased pause pausePlain pauseBiased "
            "verbOnly nounOnly both length gained lost wrongTarget other falsePlain falseBiased newFalse").split()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["group", *keys, "inputSha", "sherpa"])
    for name in args.groups:
        path = args.root / (name+".zip")
        result = run(rec, path)
        out.writerow([name, *(result[k] for k in keys), sha(path), sherpa_onnx.__version__])
        sys.stdout.flush()
