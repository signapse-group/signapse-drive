"""Generate synthetic Vietnamese QA clips outside the repository. No microphone."""
import ctypes as c
import os
from pathlib import Path
import sys
import zipfile
from clips import prompts, save

import espeakng_loader as loader
import numpy as np

out = Path(sys.argv[1]).resolve()
if out.is_relative_to(Path(__file__).resolve().parents[1]):
    raise ValueError("Use a directory outside the repository")
out.mkdir(parents=True, exist_ok=True)
engine = loader.load_library()
rate = engine.espeak_Initialize(2, 0, os.fsencode(Path(loader.get_data_path()).parent), 0)
if rate <= 0 or engine.espeak_SetVoiceByName(b"vi") != 0:
    raise RuntimeError("Vietnamese synthesis unavailable")
frames = []


@c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)
def receive(data, count, events):
    if data and count:
        frames.append(c.string_at(data, count * 2))
    return 0


engine.espeak_SetSynthCallback(receive)
engine.espeak_Synth.argtypes = [c.c_char_p, c.c_size_t, c.c_uint, c.c_int,
                               c.c_uint, c.c_uint, c.c_void_p, c.c_void_p]


def render(phrase, speed):
    frames.clear()
    if engine.espeak_SetParameter(1, speed, 0) != 0:
        raise RuntimeError("eSpeak rate change failed")
    raw = phrase.encode("utf8")
    if engine.espeak_Synth(raw, len(raw)+1, 0, 1, 0, 1, None, None) != 0 or not frames:
        raise RuntimeError("Synthesis failed")
    return np.frombuffer(b"".join(frames), dtype="<i2")


def transfer(root):
    from field_samples import SCRIPT, package
    from pipeline_samples import encode, noise

    def audio(text, speed):
        y = render(text, speed)
        return np.interp(np.arange(0, len(y), rate/16000), np.arange(len(y)), y)

    # Use the original VAIS1000 enrollment on all three voices. Do not adapt
    # the acoustic templates to the examples being scored.
    calls = ["trợ lý ơi", "trợ lý ơi bài trước", "trợ lý ơi về nhà", "trợ lý ơi mở bản đồ",
             "trợ lý ới", "trợ lý ư", "trợ lý mới", "trợ lý ư mở nhạc", "trợ lý ới về nhà",
             "đừng gọi trợ lý ơi", "trợ lý mở nhạc", "không mở bản đồ"]
    field = root / "field"
    field.mkdir(exist_ok=True)
    rng = np.random.default_rng(40041)
    for region, voice in (("north", b"vi"), ("central", b"vi-vn-x-central"), ("south", b"vi-vn-x-south")):
        if engine.espeak_SetVoiceByName(voice) != 0:
            raise RuntimeError("Missing eSpeak voice: " + region)
        name = "pilot" + region
        assets = [audio(text, 155) for text in SCRIPT]
        package(field, name, assets)
        package(field, name+"noise", (noise(x, rng) for x in assets))
        folder = root / ("wake"+region)
        folder.mkdir(exist_ok=True)
        with zipfile.ZipFile(root/"wake/eval.zip") as dev, zipfile.ZipFile(folder/"eval.zip", "x") as batch:
            for key in ("0.wav", "0.ref", "1.wav", "1.ref"):
                batch.writestr(key, dev.read(key))
            for n, speed in enumerate((135, 155, 175, 195)):
                for j, phrase in enumerate(calls):
                    index = 2 + n*len(calls) + j
                    batch.writestr(f"{index}.wav", encode(audio(phrase, speed)))
                    batch.writestr(f"{index}.ref", phrase)
        print(region, len(assets), "paired synthetic cases and 48 wake trials")


def register(root):
    """Use one northern eSpeak enrollment for all three previously synthesized voices."""
    from pipeline_samples import encode
    registered = root/"registered"
    registered.mkdir(exist_ok=True)
    with zipfile.ZipFile(registered/"wake-refs.zip", "x") as archive:
        for n, speed in enumerate((140, 165, 190)):
            for k, ending in enumerate(("ơi", "ới", "ư")):
                y = render("trợ lý "+ending, speed)
                data = np.interp(np.arange(0, len(y), rate/16000), np.arange(len(y)), y)
                archive.writestr(f"{n}-{k}.wav", encode(data))
    for voice in ("north", "central", "south"):
        folder = "wake"+voice
        (registered/folder).mkdir(exist_ok=True)
        with zipfile.ZipFile(root/folder/"eval.zip") as original, \
                zipfile.ZipFile(registered/folder/"eval.zip", "x") as target:
            for name in original.namelist():
                if name in ("0.wav", "1.wav"):
                    path = "7.wav" if name == "0.wav" else "10.wav"
                    target.write(root/"clips"/path, name)
                else:
                    target.writestr(name, original.read(name))


if sys.argv[2:] == ["--transfer"]:
    transfer(out)
elif sys.argv[2:] == ["--register"]:
    register(out)
elif len(sys.argv) == 2:
    for i, phrase in enumerate(prompts):
        save(out, i, render(phrase, 165 if i == 7 else 145), rate)
else:
    raise ValueError("Expected OUTPUT, LAB --transfer or LAB --register")
