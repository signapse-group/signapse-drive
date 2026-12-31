"""Prepare local continuous PCM streams. No speaker IDs or transcripts in the test files."""
from contextlib import contextmanager
import hashlib
import io
from pathlib import Path
import sys
import tarfile
import unicodedata
import zipfile

import numpy as np
import soundfile as sf

from fleurs import fetch

TRAIN = ("c714df11001942e0d1b3a00c0928828b30beb2e6331786032f7bf75d8ff88563",
         "016a568afc1909cfaf9efb1a2fc2f1d3311e646d9b52d05dc2e84ac0c17c34ce")
RATE = 16000
BLOCK = RATE * 2 * 1800


@contextmanager
def stream(root, name, playback=None, slots=None):
    folder = root / "stream"
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.zip"
    temp = path.with_suffix(".tmp")
    if path.exists():
        raise FileExistsError(path)
    with zipfile.ZipFile(temp, "w") as out, zipfile.ZipFile(root / "wake/eval.zip") as templates:
        out.writestr("single.wav", templates.read("0.wav"))
        out.write(root / "neural/clips/9.wav", "connected.wav")
        if playback is not None:
            out.writestr("playback.bin", playback)
        if slots is not None:
            out.writestr("slots.bin", slots)
        with out.open("audio.pcm", "w") as pcm:
            yield pcm
    temp.replace(path)


def human(root, development=False):
    """Replay complete VN-SLU recordings. Never pass labels to the detector."""
    from vn_wake import order, CALL
    for source, suffix in (("calls", ""), ("noise", "noise")):
        groups = {True: [], False: []}
        for n in ((1, 2) if development else (3, 4)):
            path = root / f"vnslu/{source}{n}.zip"
            print(source, n, hashlib.sha256(path.read_bytes()).hexdigest())
            with zipfile.ZipFile(path) as z:
                for i, tag in enumerate(order(n), start=2):
                    x = z.read(f"{i}.wav")
                    if (z.read(f"{i}.ref").decode() == CALL) != (tag == "call"):
                        raise ValueError("Changed VN-SLU annotations")
                    info = sf.info(io.BytesIO(x))
                    if (info.samplerate != RATE or info.channels != 1 or info.subtype != "PCM_16"
                            or len(x) != 44 + 2*info.frames or not 320 <= info.frames <= 12*RATE):
                        raise ValueError("Expected canonical 16 kHz speech")
                    groups[tag == "call"].append(x[44:])
        for positive, clips in groups.items():
            size = 56 if positive else 100
            if len(clips) != size or len(set(clips)) != size:
                raise ValueError("Missing or duplicate recordings")
            audio = bytearray(640 * RATE * 2)
            slots = bytearray(160)
            start = RATE  # half a second of silence
            for i, clip in enumerate(clips):
                if positive:
                    start = (16*i + 1) * RATE
                    if len(clip) > 14*RATE:
                        raise ValueError("Clip would not fit in its window")
                    slots[2*i] = 1  # only the first four seconds may contain the call
                end = start + len(clip)
                if end > len(audio):
                    raise ValueError("Insufficient playback time")
                audio[start:end] = clip
                start = end + 2*RATE
            name = ("humandev" if development else "human") + ("" if positive else "other") + suffix
            with stream(root, name, slots=slots) as out:
                out.write(audio)
            print(name, size, sum(map(len, clips))/(RATE*2), "seconds of recordings")


def negatives(root):
    src = fetch(root, "train.tsv", TRAIN[0])
    archive = fetch(root, "audio/train.tar.gz", TRAIN[1])
    lengths = {}
    for row in src.read_text(encoding="utf8").splitlines():
        _, name, _, sentence, _, length, _ = row.split("\t")
        if "trợ lý ơi" not in unicodedata.normalize("NFC", sentence.lower()):
            lengths[name] = int(length)
    pending = bytearray()
    seen = set()
    block = 0
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            name = Path(member.name).name
            if name not in lengths or not member.isfile():
                continue
            audio, rate = sf.read(io.BytesIO(tar.extractfile(member).read()), dtype="float32")
            if rate != RATE or audio.ndim != 1 or len(audio) != lengths.pop(name):
                raise ValueError("Bad FLEURS sample")
            raw = np.rint(audio.clip(-1, 1) * 32767).astype("<i2").tobytes()
            digest = hashlib.sha256(raw).digest()
            if digest in seen:
                continue
            seen.add(digest)
            pending.extend(raw)
            if len(pending) >= BLOCK:
                if np.max(np.abs(np.frombuffer(pending, dtype="<i2", count=BLOCK//2))) < 300:
                    raise ValueError("Stream has no usable amplitude")
                with stream(root, f"negative{block:02}") as pcm:
                    pcm.write(memoryview(pending)[:BLOCK])
                del pending[:BLOCK]
                block += 1
                print(block, "half-hour blocks", len(seen), "unique recordings", flush=True)
                if block == 16:
                    return
    raise ValueError("Fewer than eight hours of unique recordings")


def synthesize(voice, text, scale, rng):
    from piper_tts import SynthesisConfig
    chunks = voice.synthesize(text.strip(), SynthesisConfig(length_scale=scale))
    x = np.frombuffer(b"".join(c.audio_int16_bytes for c in chunks), "<i2")
    x = np.interp(np.arange(0, len(x), voice.config.sample_rate/RATE), np.arange(len(x)), x)
    # Keep the entire command and at least 600 ms before the next slot.
    offset = min(int(rng.integers(3200, 9601)), int(3.4 * RATE) - len(x))
    if len(x) == 0 or offset < 3200:
        raise ValueError(f"Utterance outside slot: {len(x)} frames")
    buf = np.zeros(4*RATE)
    buf[offset:offset+len(x)] = x
    return buf


def positives(root, holdout=False):
    from piper_tts import PiperVoice
    from pipeline_samples import noise
    rng = np.random.default_rng(20261230 + int(holdout))
    voice = PiperVoice.load(str(root / "vi_VN-vais1000-medium.onnx"))
    phrases = ["", "mở nhạc", "mở bản đồ", "bài tiếp theo", "giảm âm lượng", "tắt nhạc",
               "chỉ đường đến Hà Nội", "mở Spotify", "ngừng phát nhạc", "về nhà"]
    if holdout:
        phrases = ["", "tăng âm lượng", "phát nhạc", "mở Google Maps", "bài trước", "tạm dừng nhạc",
                   "chỉ đường tới Huế", "tìm trạm xăng", "bài kế tiếp", "đi về nhà"]
    with stream(root, "clean2" if holdout else "quiet") as clean, stream(root, "noise2" if holdout else "noisy") as noisy:
        for i in range(100):
            text = "trợ lý ơi " + phrases[i % len(phrases)]
            buf = synthesize(voice, text, (.825 if holdout else .85) + .05 * (i // 10), rng)
            clean.write(np.rint(buf).astype("<i2").tobytes())
            noisy.write(np.rint(noise(buf, rng)).astype("<i2").tobytes())
    print("100 paired four-second slots")


def enrollment(root):
    # These are additional independent prompts, never drawn from the scored recordings.
    from piper_tts import PiperVoice
    from pipeline_samples import encode
    rng = np.random.default_rng(7741)
    voice = PiperVoice.load(str(root / "vi_VN-vais1000-medium.onnx"))
    with zipfile.ZipFile(root / "wake-refs.zip", "x") as out:
        for i, scale in enumerate((.85, 1.1, 1.35)):
            for k, suffix in enumerate(("ơi", "ới", "ư")):
                x = synthesize(voice, f"trợ lý {suffix}", scale, rng)
                nonzero = np.flatnonzero(x)
                if not len(nonzero):
                    raise ValueError("Empty enrollment")
                out.writestr(f"{i}-{k}.wav", encode(x[nonzero[0]:nonzero[-1]+1]))
    print("Nine isolated templates for wake verification")


def confusables(root):
    from piper_tts import PiperVoice
    voice = PiperVoice.load(str(root / "vi_VN-vais1000-medium.onnx"))
    rng = np.random.default_rng(123)
    count = 0
    with stream(root, "near") as out:
        for kind in ("wake", "wakecheck", "wakeaudit", "wakefinal"):
            with zipfile.ZipFile(root / kind / "eval.zip") as z:
                for i in range(2, 50):
                    if z.read(f"{i}.ref").decode().lower().startswith("trợ lý ơi"):
                        continue
                    buf = np.zeros(4*RATE, "<i2")
                    wav = np.frombuffer(z.read(f"{i}.wav")[44:], "<i2")
                    offset = int(rng.integers(3200, 9601))
                    buf[offset:offset+len(wav)] = wav
                    out.write(buf.tobytes())
                    count += 1
        if count != 128:
            raise ValueError("Incomplete near-keyword set")
        for i in range(32):
            text = ["đừng gọi trợ lý ơi", "không gọi trợ lý ơi", "anh nói trợ lý ơi", "từ khóa trợ lý ơi"][i%4]
            buf = synthesize(voice, text, .85 + .06*(i//4), rng)
            out.write(np.rint(buf).astype("<i2").tobytes())
    print("128 confusables and 32 embedded keywords")


def stress(root):
    """Paired negatives, including confusable calls followed by commands."""
    from piper_tts import PiperVoice
    from pipeline_samples import noise
    rng = np.random.default_rng(33370)
    voice = PiperVoice.load(str(root / "vi_VN-vais1000-medium.onnx"))
    samples = []
    for kind in ("wakecontrast", "wakejoined"):
        with zipfile.ZipFile(root / kind / "eval.zip") as z:
            for i in range(2, 50):
                if z.read(f"{i}.ref").decode().lower().startswith("trợ lý ơi"):
                    continue
                wav = np.frombuffer(z.read(f"{i}.wav")[44:], "<i2")
                offset = int(rng.integers(3200, 9601))
                buf = np.zeros(4*RATE)
                buf[offset:offset+len(wav)] = wav
                samples.append(buf)
    for scale in np.linspace(.84, 1.26, 8):
        for text in ("trợ lý ới bài trước", "trợ lý ư mở Zalo"):
            samples.append(synthesize(voice, text, float(scale), rng))
    if len(samples) != 80:
        raise ValueError("Invalid negative count")
    with stream(root, "stress") as out:
        for buf in samples:
            out.write(np.rint(buf).astype("<i2").tobytes())
        for buf in samples:
            out.write(np.rint(noise(buf, rng)).astype("<i2").tobytes())
    print("80 difficult wake negatives, repeated at 10 dB")


def playback(root):
    # Ground truth from simulated TTS start/stop events. Odd slots remain eligible.
    schedule = (b"\x01" * 300 + b"\x00" * 500) * 50
    with zipfile.ZipFile(root / "stream/quiet.zip") as source, stream(root, "self", schedule) as out:
        out.write(source.read("audio.pcm"))
    print("50 simulated assistant clips interleaved with 50 live inputs")


def background(root):
    from pipeline_samples import instrumental
    x = instrumental(sys.argv[3])
    with zipfile.ZipFile(root / "stream/quiet.zip") as source, stream(root, "music") as mix, stream(root, "bed") as bed:
        with source.open("audio.pcm") as audio:
            for i in range(100):
                speech = np.frombuffer(audio.read(8*RATE), "<i2").astype(float)
                music = x[(np.arange(4*RATE) + i*4*RATE) % len(x)]
                music = music * np.linalg.norm(speech) / (np.linalg.norm(music) * np.sqrt(10))
                gain = max(1., np.max(np.abs(speech + music)) / 32767, np.max(np.abs(music)) / 32767)
                bed.write(np.rint(music / gain).astype("<i2").tobytes())
                mix.write(np.rint((speech + music) / gain).astype("<i2").tobytes())
    print("100 paired slots with and without speech on a repeated instrumental bed")


def loud(root, holdout=False):
    """Same 0 dB test on either development or separate four-second calls."""
    from pipeline_samples import instrumental
    music = instrumental(sys.argv[3])
    rng = np.random.default_rng(330813 + int(holdout))
    n = 4*RATE
    time = np.arange(n)/RATE
    suffix = "2" if holdout else ""
    clean = "clean2" if holdout else "quiet"
    offset = 12347 if holdout else 0
    with zipfile.ZipFile(root/f"stream/{clean}.zip") as source, stream(root, "lowmusic"+suffix) as bed, \
            stream(root, "lownoise"+suffix) as road, source.open("audio.pcm") as data:
        for i in range(100):
            speech = np.frombuffer(data.read(2*n), "<i2").astype(float)
            noise = rng.standard_normal(n) + 1.5*np.sin(2*np.pi*85*time + rng.uniform(0, 2*np.pi))
            for target, background in ((road, noise), (bed, music[(np.arange(n)+i*n+offset) % len(music)])):
                y = speech + background * (np.linalg.norm(speech)/np.linalg.norm(background))
                target.write(np.rint(y / max(1., np.max(abs(y))/32767)).astype("<i2").tobytes())
    print("100 four-second calls with loud music and 100 with loud noise")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use an external lab folder")
    {"negatives": negatives, "positives": positives, "holdout": lambda p: positives(p, True),
     "near": confusables, "self": playback, "music": background,
     "stress": stress, "enroll": enrollment, "loud": loud, "human": human,
     "humandev": lambda p: human(p, True),
     "loud2": lambda p: loud(p, True)}[sys.argv[2]](root)
