"""Synthesize the same prompts using an external Vietnamese Piper voice."""
from pathlib import Path
import sys
from clips import prompts, save

import numpy as np
from piper_tts import PiperVoice, SynthesisConfig

out = Path(sys.argv[1]).resolve()
if out.is_relative_to(Path(__file__).resolve().parents[1]):
    raise ValueError("Use a directory outside the repository")
out.mkdir(parents=True, exist_ok=True)
voice = PiperVoice.load(sys.argv[2])
rate = voice.config.sample_rate
for i, phrase in enumerate(prompts):
    config = SynthesisConfig(length_scale=0.85 if i == 7 else 1.0)
    audio = b"".join(chunk.audio_int16_bytes for chunk in voice.synthesize(phrase, config))
    x = np.frombuffer(audio, dtype="<i2")
    save(out, i, x, rate)
