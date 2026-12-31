"""Measure possible short-utterance front ends on PC. No actions and no transcripts."""
from argparse import ArgumentParser
import csv
from pathlib import Path
import sys
import zipfile

import numpy as np
import sherpa_onnx

from cabin import sha
from stream_probe import words


def models(root):
    assets = Path(__file__).resolve().parents[1] / "app/src/main/assets"
    folder = root / "cabin-r4"
    paths = [root/"r4-extended.onnx", root/"silero.onnx"]
    checksums = ["349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734",
                 "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f"]
    for line in (assets / "r4.sha256").read_text().splitlines():
        digest, name = line.split()
        if name != "r4-encoder.onnx":
            paths.append(folder/name)
            checksums.append(digest)
    if list(map(sha, paths)) != checksums:
        raise ValueError("Restore the pinned R4 and VAD files")
    asr = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(paths[0]), decoder=str(folder/"r4-decoder.onnx"),
        joiner=str(folder/"r4-joiner.onnx"), tokens=str(folder/"tokens.txt"),
        num_threads=1, decoding_method="modified_beam_search", max_active_paths=16)
    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model = str(paths[1])
    config.silero_vad.min_silence_duration = 0.45
    config.silero_vad.min_speech_duration = 0.15
    config.sample_rate = 16000
    detector = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=20)
    return asr, detector


def segments(detector, x):
    detector.reset()
    while not detector.empty():
        detector.pop()
    count = 0
    for frame in np.pad(x, (0, (-(len(x)+16000)) % 512 + 16000)).reshape(-1, 512):
        detector.accept_waveform(frame)
        while not detector.empty():
            count += 1
            detector.pop()
    return count


def filtered(x, subtract):
    # 32 ms FFT, 50% overlap, complementary analysis/synthesis windows.
    frame = 512
    hop = frame // 2
    window = np.sqrt(np.hanning(frame+1)[:-1])
    audio = np.pad(x, (hop, hop + (-len(x)) % hop))
    blocks = np.lib.stride_tricks.sliding_window_view(audio, frame)[::hop]
    bins = np.fft.rfft(blocks * window)
    if subtract:
        # Estimate the floor in each frequency band on the whole utterance.
        power = abs(bins)**2
        floor = np.quantile(power[1:-1], .2, axis=0)
        gain = np.clip(1. - 4. * floor / np.maximum(power, 1e-12), .04, 1.)
        bins *= np.sqrt(gain)
    bins[:, :5] = 0
    bins[:, 193:] = 0
    y = np.zeros_like(audio)
    for i, block in enumerate(np.fft.irfft(bins) * window):
        y[i*hop:i*hop+frame] += block
    return y[hop:hop+len(x)].clip(-1., 1.)


MODES = ("original", "tail", "band", "subtract", "double")


def measure(asr, vad, x, mode):
    audio = filtered(x, mode == "subtract") if mode in ("band", "subtract") else x
    count = segments(vad, audio)
    if count != 1:
        return count, ""
    if mode == "double":
        samples = np.pad(np.tile(audio, 2), (3200, 0))
    else:
        samples = np.pad(audio, (1600 if len(x) <= 32000 else 0, 3200 if mode == "tail" else 0))
    stream = asr.create_stream()
    stream.accept_waveform(16000, samples)
    asr.decode_stream(stream)
    result = words(stream.result.text)
    if mode == "double":
        if not result or len(result) % 2 or result[:len(result)//2] != result[len(result)//2:]:
            return count, ""
        result = result[:len(result)//2]
    return count, " ".join(result)


def screen(root, groups, modes):
    asr, vad = models(root)
    targets = ("mở nhạc", "tắt nhạc", "dừng nhạc")
    for name in groups:
        path = root / (name+".zip")
        digest = sha(path)
        with zipfile.ZipFile(path) as archive:
            n = len(archive.namelist()) // 2
            rows = []
            for i in range(n):
                x = np.frombuffer(archive.read(f"{i}.wav")[44:], "<i2").astype("f") / 32768
                if not 320 <= len(x) <= 192000:
                    raise ValueError("Expected 16 kHz utterance")
                ref = " ".join(words(archive.read(f"{i}.ref").decode("utf-8-sig")))
                rows.append((x, ref))
        previous = set()
        for mode in modes:
            exact = set()
            labels = [0, 0, 0]
            rivals = wrong = no_speech = split = pause_asks = 0
            for i, (x, ref) in enumerate(rows):
                count, pred = measure(asr, vad, x, mode)
                no_speech += count == 0
                split += count > 1
                if pred == ref:
                    exact.add(i)
                    if ref in targets:
                        labels[targets.index(ref)] += 1
                elif pred in targets:
                    rivals += ref not in targets
                    wrong += ref in targets
                    pause_asks += pred == targets[2]
            if mode == "original":
                previous = exact
            yield dict(batch=name, mode=mode, cases=n, noSpeech=no_speech, split=split, exact=len(exact),
                       gained=len(exact-previous), lost=len(previous-exact), play=labels[0], off=labels[1],
                       pause=labels[2], confusedMusic=wrong, rivalsAsMusic=rivals,
                       otherAsPause=pause_asks, inputSha=digest, sherpa=sherpa_onnx.__version__)


GROUPS = ("room/pause1", "room/pausenoise1", "room/rivals1", "room/rivalsnoise1",
          "room/pause2", "room/pausenoise2", "room/rivals2", "room/rivalsnoise2",
          "vkyc/dev", "pairs/eval", "negative/eval", "challenge/eval", "vkyc/off1",
          "vkyc/off2", "pairs-noise/eval", "negative-noise/eval", "challenge-noise/eval")

if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("groups", choices=GROUPS, nargs="+")
    cli.add_argument("--modes", choices=MODES[1:], nargs="+", default=MODES[1:])
    args = cli.parse_args()
    root = args.root.resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        cli.error("Use external inputs")
    writer = None
    for row in screen(root, args.groups, ("original", *args.modes)):
        if writer is None:
            writer = csv.DictWriter(sys.stdout, row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        sys.stdout.flush()
