"""Generate synthetic Vietnamese QA clips outside the repository. No microphone."""
import ctypes as c
import os
from pathlib import Path
import sys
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
for i, phrase in enumerate(prompts):
    frames.clear()
    engine.espeak_SetParameter(1, 165 if i == 7 else 145, 0)
    raw = phrase.encode("utf8")
    if engine.espeak_Synth(raw, len(raw)+1, 0, 1, 0, 1, None, None) != 0 or not frames:
        raise RuntimeError(i)
    x = np.frombuffer(b"".join(frames), dtype="<i2")
    save(out, i, x, rate)
