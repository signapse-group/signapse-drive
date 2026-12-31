"""Paired M1 field protocol. Do not put recordings or the working lab inside Git."""
import argparse
import hashlib
import io
from pathlib import Path
import wave
import zipfile

import numpy as np

from pipeline_samples import encode, instrumental, noise


# 10 navigation, 10 music, 5 apps, 5 negatives. Fictional music names, no music content.
SCRIPT = [
    "chỉ đường đến Hà Nội", "chỉ đường đến Đà Nẵng", "chỉ đường đến Hồ Tây",
    "dẫn đường đến sân bay Nội Bài", "dẫn đường đến sân bay Tân Sơn Nhất",
    "tìm quán ăn", "tìm trạm xăng", "về nhà",
    "chỉ đường đến số mười đường Trần Phú quận một", "chỉ đường đến đường Trần Phú quận Hà Đông",
    "mở nhạc", "tắt nhạc", "dừng nhạc", "tạm dừng nhạc", "bài tiếp theo", "bài trước",
    "phát bài ngày mai xa", "phát bài ngày mai xanh", "nghe nhạc của An Hà", "nghe nhạc của An Hạ",
    "mở bản đồ", "mở Spotify", "mở Zalo", "mở Google Maps", "mở YouTube",
    "đừng mở nhạc", "không tắt nhạc", "hủy lệnh", "mở nhạc rồi tắt nhạc", "hôm nay trời đẹp",
]


def package(folder, name, rows):
    target = folder / f"{name}.zip"
    if target.exists():
        raise FileExistsError(name)
    temp = target.with_suffix(".tmp")
    with zipfile.ZipFile(temp, "w") as out:
        for index, samples in enumerate(rows):
            if not 0 < len(samples) <= 192000 or not np.any(samples):
                raise ValueError(f"Invalid audio in {name}, case {index}")
            out.writestr(f"{index}.wav", encode(samples))
            out.writestr(f"{index}.ref", SCRIPT[index % len(SCRIPT)])
    temp.replace(target)


def pilot(root, folder):
    from piper_tts import PiperVoice
    voice = PiperVoice.load(str(root / "vi_VN-vais1000-medium.onnx"))
    rng = np.random.default_rng(3301)
    data = []
    for prompt in SCRIPT:
        x = np.frombuffer(b"".join(c.audio_int16_bytes for c in voice.synthesize(prompt)), "<i2")
        data.append(np.interp(np.arange(0, len(x), voice.config.sample_rate/16000), np.arange(len(x)), x))
    package(folder, "pilot", data)
    package(folder, "pilotnoise", (noise(x, rng) for x in data))


def pause_conditions(root, track):
    """One recording only. Keep the original and vary the background, not the words."""
    directory = root / "real-stop"
    with zipfile.ZipFile(directory/"pause.zip") as source:
        original = source.read("0.wav")
        ref = source.read("0.ref").decode("utf-8-sig").lower().strip()
    if ref != "dừng nhạc":
        raise ValueError("Unexpected pause label")
    with wave.open(io.BytesIO(original)) as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
            raise ValueError("Expected mono PCM16 at 16 kHz")
        voice = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").astype(float)
    music = instrumental(track)
    if not voice.any() or not 0 < len(voice) <= min(len(music), 192000):
        raise ValueError("Invalid recording or short background")
    rng = np.random.default_rng(40074)
    t = np.arange(len(voice))/16000
    road = [rng.standard_normal(len(t))+1.5*np.sin(2*np.pi*85*t+rng.uniform(0, 2*np.pi)) for _ in range(4)]
    offsets = rng.integers(0, len(music)-len(t)+1, 4)
    sections = [music[i:i+len(t)] for i in offsets]
    trials = [original]
    for backgrounds in (road, sections):
        for db in (20, 10, 0):
            for bed in backgrounds:
                if not bed.any():
                    raise ValueError("Silent background")
                x = voice + bed * (np.linalg.norm(voice)/np.linalg.norm(bed)) * 10**(-db/20)
                trials.append(encode(x / max(1., np.max(abs(x))/32767)))
    if len(set(trials)) != 25:
        raise ValueError("Duplicate mix")
    with zipfile.ZipFile(directory/"conditions.zip", "x") as z:
        for i, trial in enumerate(trials):
            z.writestr(f"{i}.wav", trial)
            z.writestr(f"{i}.ref", ref)
    print("One source, 24 derived cases")


def prepare(folder):
    batches = {}
    seen = set()
    for condition in ("quiet", "noise"):
        for speaker in range(1, 7):
            key = f"{condition}{(speaker+1)//2}"
            for index in range(30):
                path = folder / "wav" / f"{speaker:02}" / condition / f"{index:02}.wav"
                with wave.open(str(path)) as wav:
                    if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
                        raise ValueError(f"Expected 16 kHz mono PCM16 in {key}, case {index}")
                    if not 0 < wav.getnframes() <= 192000:
                        raise ValueError(f"Duration out of bounds in {key}, case {index}")
                    raw = wav.readframes(wav.getnframes())
                    if len(raw) != 2*wav.getnframes():
                        raise ValueError("Truncated recording")
                digest = hashlib.sha256(raw).digest()
                if digest in seen or not any(raw):
                    raise ValueError(f"Repeated or silent recording in {key}, case {index}")
                seen.add(digest)
                batches.setdefault(key, []).append(np.frombuffer(raw, "<i2"))
    if any((folder / f"{name}.zip").exists() for name in batches):
        raise FileExistsError("Use a fresh directory for a new field run")
    for name, data in batches.items():
        package(folder, name, data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("mode", choices=("prompts", "pilot", "prepare", "pause"))
    cli.add_argument("--music", type=Path, help="Local background WAV for the pause sensitivity test")
    args = cli.parse_args()
    folder = (args.lab / "field").resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use an external data folder")
    folder.mkdir(parents=True, exist_ok=True)
    if args.mode == "pause":
        if args.music is None:
            cli.error("pause needs --music")
        pause_conditions(args.lab.resolve(), args.music)
    elif args.mode == "prompts":
        with (folder / "prompts.txt").open("x", encoding="utf8") as f:
            for i, text in enumerate(SCRIPT):
                print(f"{i:02} {text}", file=f)
    elif args.mode == "pilot":
        pilot(args.lab, folder)
    else:
        prepare(folder)
