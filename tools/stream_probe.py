"""Screen final-frame padding with the local R1 model before repeating Android trials."""
import argparse
import csv
from pathlib import Path
import re
import sys
import unicodedata
import zipfile

import numpy as np
import sherpa_onnx

from cabin import sha
from pipeline_samples import PROMPTS


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text.lower()))


def errors(reference, actual):
    row = list(range(len(actual) + 1))
    for i, word in enumerate(reference, start=1):
        new = [i]
        for j, other in enumerate(actual, start=1):
            new.append(min(new[-1]+1, row[j]+1, row[j-1]+int(word != other)))
        row = new
    return row[-1]


def runner(root, chunk):
    folder = root / "cabin-r1"
    pins = Path(__file__).resolve().parents[1] / "app/src/main/assets/r1.sha256"
    for line in pins.read_text().splitlines():
        expected, name = line.split("  ")
        if sha(folder / name) != expected:
            raise ValueError("Unexpected streaming model")
    return sherpa_onnx.OnlineRecognizer.from_transducer(
        encoder=str(folder / f"{chunk}-encoder.onnx"),
        decoder=str(folder / "r1-decoder.onnx"), joiner=str(folder / "r1-joiner.onnx"),
        tokens=str(folder / "tokens.txt"), num_threads=1, enable_endpoint_detection=False,
        decoding_method="modified_beam_search", max_active_paths=16)


def decode(asr, raw, tail):
    stream = asr.create_stream()
    samples = np.pad(raw, (1600 if len(raw) <= 32000 else 0, 16*tail))
    for i in range(0, len(samples), 1600):
        stream.accept_waveform(16000, samples[i:i+1600])
        while asr.is_ready(stream):
            asr.decode_stream(stream)
    stream.input_finished()
    while asr.is_ready(stream):
        asr.decode_stream(stream)
    return words(asr.get_result(stream))


def sweep(root, chunk, tails):
    asr = runner(root, chunk)
    with zipfile.ZipFile(root / "scenario/eval.zip") as batch:
        for tail in tails:
            total = wrong = short = empty = hit = unsafe = 0
            for i in range(60):
                reference = words(PROMPTS[i % len(PROMPTS)])
                if words(batch.read(f"{i}.ref").decode()) != reference:
                    raise ValueError("Unexpected reference order")
                x = np.frombuffer(batch.read(f"{i}.wav")[44:], "<i2").astype("float32") / 32768
                hyp = decode(asr, x, tail)
                total += len(reference)
                wrong += errors(reference, hyp)
                empty += not hyp
                short += len(hyp) < len(reference)
                hit += reference == hyp and i % 20 < 12
                unsafe += i % 20 == 16 and len(hyp) <= 2
            yield [chunk, tail, total, wrong, short, empty, hit, unsafe]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--tail", type=int, choices=range(0, 1501), nargs="+", default=[0, 450, 660, 960])
    args = cli.parse_args()
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(["chunk", "tailMs", "words", "errors", "shorter", "empty", "exactCommands", "compoundAtMostTwoWords"])
    for name in ("c16", "c32"):
        for row in sweep(args.lab, name, args.tail):
            output.writerow(row)
            sys.stdout.flush()
