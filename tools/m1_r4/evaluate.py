"""Paired PC screen only. No decisions, transcripts or per-person metrics."""
from adapt import REPO, corpus, paths, sha
import argparse
import csv
from pathlib import Path
import hashlib
import sys
import zipfile

import numpy as np
import sherpa_onnx
from stream_probe import words, errors


def batch(root, key):
    if key == "alignment-dev":
        for dev, text, x in corpus(root):
            if dev:
                yield words(text), x
        return
    with zipfile.ZipFile(root / (key+".zip")) as z:
        for i in range(len(z.namelist())//2):
            x = np.frombuffer(z.read(f"{i}.wav")[44:], "<i2").astype("f") / 32768
            yield words(z.read(f"{i}.ref").decode("utf-8-sig")), x


def verify_inputs(lab, groups):
    # Compare the same ZIP bytes as the Android R benchmark. The alignment
    # set is constructed directly from the pinned source archives instead.
    with (REPO / "emulator/M1-r-matrix.csv").open(encoding="utf-8-sig", newline="") as f:
        hashes = {row["batch"].split("-vi-")[0]: row["inputSha"].lower() for row in csv.DictReader(f)}
    if len(groups) != len(set(groups)):
        raise ValueError("Repeated batch")
    for group in groups:
        if group == "alignment-dev":
            continue
        name = group.removesuffix("/eval").replace("/", "-")
        if sha(lab / (group+".zip")) != hashes[name]:
            raise ValueError("Input differs from R. Keep a separate baseline for different data.")


def support_fn(lab):
    from m1_music.study import read_model, PRIMARY, ALTERNATE
    from music_verifier import features, scores
    primary, alt = lab/"music-veto.f32", lab/"music-veto-bed.f32"
    if (sha(primary), sha(alt)) != (PRIMARY, ALTERNATE):
        raise ValueError("Wrong baseline verifier")
    params = read_model(primary), read_model(alt)

    def support(x):
        blocks = np.square(x[:len(x)//320*320].astype(float).reshape(-1, 320)).sum(axis=1)
        raised = (8000 <= len(x) <= 192000 and blocks.sum() > 0 and
                  5*np.sort(blocks)[len(blocks)//4]*len(blocks) >= blocks.sum())
        return scores(features(x)[None], params[int(raised)])[0]
    return support


def evaluate(lab, candidate, groups, constrained=False, acoustic=False, extended=False, trust=False):
    work, model = paths(lab)
    verify_inputs(lab, groups)
    trial = work / ("candidate-half.onnx" if trust else
                    "candidate-contrast.onnx" if constrained else "candidate.onnx")
    support = support_fn(lab) if acoustic else None
    encoder = lab/"r4-extended.onnx" if extended else model/"r4-encoder.onnx"
    if extended and sha(encoder) != "349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734":
        raise ValueError("Unverified extended encoder")
    if sha(trial) != candidate.lower():
        raise ValueError("Candidate pin mismatch")
    targets = ("mở nhạc", "tắt nhạc", "dừng nhạc")

    def recognize(key, joiner):
        engine = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(encoder), decoder=str(model/"r4-decoder.onnx"),
            joiner=str(joiner), tokens=str(model/"tokens.txt"), num_threads=1,
            decoding_method="modified_beam_search", max_active_paths=16)
        for ref, x in batch(lab, key):
            stream = engine.create_stream()
            stream.accept_waveform(16000, np.pad(x, (1600 if len(x) <= 32000 else 0, 0)))
            engine.decode_stream(stream)
            yield ref, x, words(stream.result.text)

    for key in groups:
        by_group = {}
        # Only one runtime is live at once. Retain the short baseline outputs
        # in memory just until the paired pass, never in reports.
        base = [(ref, hashlib.sha256(x.tobytes()).digest(), tokens)
                for ref, x, tokens in recognize(key, model/"r4-joiner.onnx")]
        for (prior_ref, digest, a), (ref, x, b) in zip(base, recognize(key, trial), strict=True):
            if ref != prior_ref or hashlib.sha256(x.tobytes()).digest() != digest:
                raise ValueError("Unpaired recordings or changed order")
            text = " ".join(ref)
            group = {targets[0]: "play", targets[1]: "stop", targets[2]: "pause"}.get(text, "other")
            r = by_group.setdefault(group, dict.fromkeys(
                "cases words baseErrors trialErrors before after gained lost baseMusicError trialMusicError newMusicError".split(), 0))
            r["cases"] += 1
            r["words"] += len(ref)
            r["baseErrors"] += errors(ref, a)
            r["trialErrors"] += errors(ref, b)
            r["before"] += a == ref
            r["after"] += b == ref
            r["gained"] += b == ref and a != ref
            r["lost"] += a == ref and b != ref
            r["baseMusicError"] += a != ref and " ".join(a) in targets
            r["trialMusicError"] += b != ref and " ".join(b) in targets
            r["newMusicError"] += b != ref and b != a and " ".join(b) in targets
            if support:
                points = support(x)
                for result, suffix in ((a, "Before"), (b, "After")):
                    value = " ".join(result)
                    supported = value in targets[:2] and .8 <= points[targets.index(value)] <= 1.
                    for name, flag in (("correctSupported", result == ref), ("otherSupported", result != ref)):
                        r.setdefault(name + suffix, 0)
                        r[name + suffix] += int(supported and flag)
        for name, values in sorted(by_group.items()):
            yield dict(batch=key, group=name, **values, encoder=encoder.name, candidateSha=candidate,
                       sherpa=sherpa_onnx.__version__)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("pin")
    variant = cli.add_mutually_exclusive_group()
    variant.add_argument("--constrained", action="store_true")
    variant.add_argument("--trust", action="store_true")
    cli.add_argument("--acoustic", action="store_true")
    cli.add_argument("--extended", action="store_true")
    cli.add_argument("groups", nargs="+", choices=(
        "alignment-dev", "vkyc/dev", "pairs/eval", "negative/eval", "pairs-noise/eval",
        "negative-noise/eval", "challenge/eval", "challenge-noise/eval", "vkyc/off1", "vkyc/off2",
        "vkyc/test1", "vkyc/test2", "vkyc/test3",
        "vkyc/unseen1", "vkyc/unseen2", "vkyc/unseen3", "vkyc/noise1", "vkyc/noise2", "vkyc/noise3"))
    args = cli.parse_args()
    writer = None
    for row in evaluate(args.lab.resolve(), args.pin, args.groups, args.constrained, args.acoustic, args.extended,
                        args.trust):
        if writer is None:
            writer = csv.DictWriter(sys.stdout, row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
