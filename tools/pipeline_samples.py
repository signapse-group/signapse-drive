"""Paired clean and noisy Vietnamese M1 Lab fixtures, outside the checkout."""
import io
from pathlib import Path
import sys
import wave
import zipfile

import numpy as np

PROMPTS = [
    "mở nhạc", "tắt nhạc", "dừng phát nhạc", "bài tiếp theo", "bài trước",
    "mở bản đồ", "mở Spotify", "chỉ đường đến Hà Nội", "chỉ đường đến Đà Nẵng",
    "chỉ đường đến Hồ Tây", "dẫn đường đến sân bay Nội Bài", "âm lượng năm mươi phần trăm",
    "đừng mở nhạc", "không tắt nhạc", "đừng chỉ đường đến Hà Nội", "hủy lệnh",
    "mở nhạc rồi tắt nhạc", "tắt tivi", "mở cửa", "hôm nay trời đẹp",
]

# All must abstain. The annotations are for the scorer alone.
NEGATIVES = [
    "đừng có tắt nhạc", "khỏi tắt nhạc", "chớ mở nhạc", "không cần mở nhạc",
    "đừng bật nhạc", "đừng phát nhạc", "không phải tắt nhạc", "chưa muốn nghe nhạc",
    "tắt nhạc rồi mở nhạc", "mở nhạc xong tắt nhạc", "mở bản đồ rồi về nhà", "tăng âm lượng rồi giảm âm lượng",
    "tắt nhạc được không", "mở nhạc chưa", "mở nhạc hay mở bản đồ", "tắt nhạc à",
    "tắc nhạc", "tác nhạc", "tắt nhạt", "tắt nhật", "rừng nhạc", "dùng nhạc", "đừng nhạc", "mở nhà",
    "chỉ đường đến Hà Nội rồi về nhà", "đừng chỉ đường tới Đà Nẵng", "hủy chỉ đường đến Hà Nội",
    "mở bản đồ được không", "đừng về nhà", "không tìm quán ăn", "thôi bỏ đi", "tôi nói là mở nhạc",
]

PAIRS = ["mở nhạc", "tắt nhạc", "mở nhà", "mở nhạt", "mở nhắc", "mở nhật",
         "tắt nhà", "tắt nhạt", "tác nhạc", "tắc nhạc"]

# Secondary regression after adding the optional repeat decoder. No valid whole command.
CHALLENGE = [
    "tất nhạc", "tách nhạc", "tạt nhạc", "thắt nhạc", "thích nhạc", "tác nhạc",
    "tắt nhắc", "tắc nhật", "tập nhảy", "tắt nhật", "tắt nhà", "tắt nhạt",
    "tắt nhạc hả", "tắt nhạc rồi à", "tắt nhạc chưa", "tôi bảo đừng tắt nhạc",
    "không được tắt nhạc", "chưa cần tắt nhạc", "đừng có tắt nhạc", "tắt nhạc rồi mở nhạc",
    "mở nhà", "rừng nhạc", "đừng nhạc", "dùng nhạc",
]


def encode(samples):
    data = io.BytesIO()
    with wave.open(data, "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", ""))
        out.writeframes(np.rint(samples.clip(-32768, 32767)).astype("<i2").tobytes())
    return data.getvalue()


def noise(x, rng):
    # Low-frequency rumble plus broadband noise, scaled to 10 dB over the whole clip.
    t = np.arange(len(x)) / 16000
    n = rng.standard_normal(len(x)) + 1.5 * np.sin(2*np.pi*85*t + rng.uniform(0, 2*np.pi))
    n *= np.linalg.norm(x) / (np.linalg.norm(n) * np.sqrt(10))
    y = x + n
    return y / max(1., np.max(np.abs(y)) / 32767)


def instrumental(path):
    import soundfile as sf
    x, rate = sf.read(path, always_2d=True)
    if rate != 48000 or len(x) < rate * 4 or not np.isfinite(x).all() or not x.any():
        raise ValueError("Expected a nonempty 48 kHz background recording")
    # Low-pass the mono mix before 48 kHz to 16 kHz decimation.
    kernel = np.sinc(np.arange(-48, 49) * .31) * np.hanning(97)
    return np.convolve(x.mean(axis=1), kernel / kernel.sum(), mode="same")[::3]


def build(root, model, mode=""):
    from piper_tts import PiperVoice, SynthesisConfig
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use a directory outside the repository")
    if mode == "--pairs":
        names, prompts, scales, seed = ("pairs", "pairs-noise"), PAIRS, [.83 + i*.047 for i in range(10)], 3302
    elif mode == "--challenge":
        names, prompts, scales, seed = ("challenge", "challenge-noise"), CHALLENGE, [.87, 1.01, 1.17, 1.33], 3304
    elif mode == "--negatives":
        names, prompts, scales, seed = ("negative", "negative-noise"), NEGATIVES, [.89, 1.04, 1.23], 20261230
    else:
        names, prompts, scales, seed = ("scenario", "noise"), PROMPTS, [.93, 1.07, 1.21], 20261229
    paths = [root / name / "eval.zip" for name in names]
    for path in paths:
        if path.exists():
            raise FileExistsError(path)
        path.parent.mkdir(parents=True, exist_ok=True)
    voice = PiperVoice.load(model)
    rng = np.random.default_rng(seed)
    with zipfile.ZipFile(paths[0], "x") as clean, zipfile.ZipFile(paths[1], "x") as noisy:
        for k, scale in enumerate(scales):
            for j, text in enumerate(prompts):
                i = k * len(prompts) + j
                chunks = voice.synthesize(text, SynthesisConfig(length_scale=scale))
                x = np.frombuffer(b"".join(c.audio_int16_bytes for c in chunks), "<i2")
                x = np.interp(np.arange(0, len(x), voice.config.sample_rate/16000), np.arange(len(x)), x)
                if not 0 < len(x) <= 192000 or not np.any(x):
                    raise ValueError(f"Bad clip {i}")
                for archive, audio in ((clean, x), (noisy, noise(x, rng))):
                    archive.writestr(f"{i}.wav", encode(audio))
                    archive.writestr(f"{i}.ref", text)


if __name__ == "__main__":
    if sys.argv[3:] not in ([], ["--negatives"], ["--pairs"], ["--challenge"]):
        raise ValueError("Expected LAB PIPER_MODEL [--negatives|--pairs|--challenge]")
    build(Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3] if len(sys.argv) == 4 else "")
