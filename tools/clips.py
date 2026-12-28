from pathlib import Path
import wave

import numpy as np

# Synthetic prompts only. Indices correspond to the lab scorecard.
prompts = ["mở bản đồ", "dừng nhạc", "bài tiếp theo", "mở nhạc",
           "chỉ đường đến Hà Nội", "đừng mở nhạc", "hôm nay trời đẹp",
           "trợ lý ơi", "trợ lý ơi", "trợ lý ơi mở bản đồ", "trợ lý mới"]


def save(out: Path, i, x, rate):
    y = np.interp(np.arange(0, len(x), rate/16000), np.arange(len(x)), x)
    with wave.open(str(out / f"{i}.wav"), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(y.astype("<i2").tobytes())
    print(i, len(y))
