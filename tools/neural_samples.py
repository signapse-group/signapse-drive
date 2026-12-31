"""Synthesize the same prompts using an external Vietnamese Piper voice."""
from pathlib import Path
import sys
import tempfile
import zipfile
from clips import prompts, save

import numpy as np
from piper_tts import PiperVoice, SynthesisConfig

out = Path(sys.argv[1]).resolve()
if out.is_relative_to(Path(__file__).resolve().parents[1]):
    raise ValueError("Use a directory outside the repository")
out.mkdir(parents=True, exist_ok=True)
voice = PiperVoice.load(sys.argv[2])
rate = voice.config.sample_rate


def synthesize(folder, i, phrase, scale):
    config = SynthesisConfig(length_scale=scale)
    audio = b"".join(chunk.audio_int16_bytes for chunk in voice.synthesize(phrase, config))
    x = np.frombuffer(audio, dtype="<i2")
    save(folder, i, x, rate)


if sys.argv[3:] in (["--validation"], ["--short"], ["--playback"], ["--off"],
                   ["--wake"], ["--wake-check"], ["--wake-audit"], ["--wake-final"], ["--wake-joined"],
                   ["--wake-contrast"], ["--wake-blind"]):
    phrases = prompts[:7] + ["không mở bản đồ", "đừng dừng nhạc", "không chỉ đường đến Hà Nội",
                            "đừng mở bản đồ", "không mở nhạc"]
    scales = [0.9, 1.1, 1.2]
    if sys.argv[3] == "--short":
        phrases = ["dừng nhạc", "mở nhạc", "nhạc", "dừng", "đừng", "đừng nhạc",
                   "không dừng nhạc", "đừng dừng nhạc", "đừng mở nhạc", "không mở nhạc",
                   "chưa mở nhạc", "dùng nhạc", "nghe nhạc", "đang mở nhạc", "rừng nhạc", "mở âm nhạc"]
        scales = [0.85, 1.0, 1.15]
    if sys.argv[3] == "--playback":
        stops = ["dừng phát nhạc", "ngừng phát nhạc", "tạm dừng nhạc"]
        phrases = stops + [prefix + t for prefix in ("đừng ", "không ") for t in stops]
    if sys.argv[3] == "--off":
        phrases = ["tắt nhạc", "đừng tắt nhạc", "không tắt nhạc", "chưa tắt nhạc", "thôi đừng tắt nhạc",
                   "tắt nhạc và mở bản đồ", "tắt tivi", "tắt máy", "tắt đèn", "tắt quạt",
                   "tìm nhạc", "tải nhạc", "thích nhạc", "tập nhạc", "tắt", "nhạc",
                   "tắc nhạc", "tác nhạc", "tắt nhà", "tắt nhạt", "tắt nhạc chưa"]
        scales = [0.85, 1.0, 1.15]
    if sys.argv[3] == "--wake":
        phrases = ["trợ lý ơi", "trợ lý ơi mở bản đồ", "trợ lý ơi tắt nhạc", "trợ lý ơi bài tiếp",
                   "trợ lý mới", "trợ lý thôi", "trợ lý", "trợ lý nào", "trợ lý mở bản đồ",
                   "cho tôi hỏi", "mở nhạc", "đừng mở nhạc"]
        scales = [0.8, 1.0, 1.2, 1.4]
    if sys.argv[3] == "--wake-check":
        phrases = ["trợ lý ơi", "trợ lý ơi về nhà", "trợ lý ơi phát nhạc", "trợ lý ơi chỉ đường đến Hà Nội",
                   "trợ lý ư", "trợ lý đâu", "trợ lý thôi nào", "trợ lý mới đến", "trợ lý mở nhạc",
                   "chị Ly ơi", "trợ lý tắt nhạc", "không mở bản đồ"]
        scales = [0.9, 1.1, 1.3, 1.5]
    if sys.argv[3] == "--wake-audit":
        phrases = ["trợ lý ơi", "trợ lý ơi dẫn đường", "trợ lý ơi mở nhạc", "trợ lý ơi giảm âm lượng",
                   "trợ lý ư", "trợ lý à", "trợ lý tên gì", "trợ lý mới ơi", "chú Lý ơi",
                   "trợ lý ới", "trợ lý tắt tiếng", "tôi cần trợ lý"]
        scales = [0.95, 1.05, 1.25, 1.35]
    if sys.argv[3] == "--wake-final":
        phrases = ["trợ lý ơi", "trợ lý ơi tìm quán ăn", "trợ lý ơi mở Spotify", "trợ lý ơi tăng âm lượng",
                   "trợ lý ạ", "trợ lý ấy", "trợ lý ở đâu", "trợ lý hỏi", "trợ lý à",
                   "trợ lý ư", "trợ lý nghe nhạc", "anh Lý ơi"]
        scales = [0.88, 1.08, 1.18, 1.38]
    if sys.argv[3] == "--wake-joined":
        phrases = ["trợ lý ơi", "trợ lý ơi mở Zalo", "trợ lý ơi bài trước", "trợ lý ơi giảm âm lượng",
                   "trợ lý ới mở nhạc", "trợ lý ư mở bản đồ", "trợ lý mới mở nhạc", "chú Lý ơi mở nhạc",
                   "trợ lý à về nhà", "trợ lý ới về nhà", "trợ lý ạ tăng âm lượng", "anh Lý ơi bài trước"]
        scales = [0.91, 1.02, 1.16, 1.31]
    if sys.argv[3] == "--wake-contrast":
        # Fresh, stand-alone calls and easily confused final syllables.
        phrases = ["trợ lý ơi", "trợ lý ới", "trợ lý ư"]
        scales = [0.82 + .04*i for i in range(16)]
    if sys.argv[3] == "--wake-blind":
        phrases = ["trợ lý ơi", "trợ lý ới", "trợ lý ư", "trợ lý ơi tìm trạm xăng",
                   "trợ lý ư bài tiếp", "trợ lý ới mở Zalo"]
        scales = [0.865 + .07*i for i in range(8)]
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(out / "eval.zip", "x") as archive:
        offset = 0
        if sys.argv[3].startswith("--wake-"):
            # Reuse both reference recordings, never synthesize test-specific templates.
            with zipfile.ZipFile(out.parent / "wake/eval.zip") as dev:
                for item in ("0.wav", "0.ref", "1.wav", "1.ref"):
                    archive.writestr(item, dev.read(item))
            offset = 2
        if sys.argv[3] == "--wake":
            for i, phrase in enumerate(["trợ lý ơi", "trợ lý mới"]):
                synthesize(Path(tmp), i, phrase, 0.85)
                archive.write(Path(tmp) / f"{i}.wav", f"{i}.wav")
                archive.writestr(f"{i}.ref", phrase)
            offset = 2
        for k, scale in enumerate(scales):
            for j, phrase in enumerate(phrases):
                i = offset + k * len(phrases) + j
                synthesize(Path(tmp), i, phrase, scale)
                archive.write(Path(tmp) / f"{i}.wav", f"{i}.wav")
                archive.writestr(f"{i}.ref", phrase)
elif len(sys.argv) == 3:
    for i, phrase in enumerate(prompts):
        synthesize(out, i, phrase, 0.85 if i == 7 else 1.0)
else:
    raise ValueError("Expected output folder, voice and one optional fixture set flag")
