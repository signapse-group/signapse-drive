"""Local speaker-disjoint batches from nmnhut/vkyc-data, recordings only (MPL-2.0)."""
import hashlib
import io
from pathlib import Path
import re
import sys
import urllib.request
import wave
import zipfile

import soundfile as sf

REV = "79fecf4d6b988cd09b2fc64132664eb722ce255c"
FILES = {
    "mo_nhac": ("mở nhạc", "22eb878e4fa9c201df4999cc10bd7c6e7df8c4c5904fabe7002be926ee36e61e"),
    "tat_nhac": ("tắt nhạc", "27ec5041ca5c28e73a7b6a0b56d89140db852cfcdcabf71682981c9906ddb097"),
    "mo_cua": ("mở cửa", "0ccc541f59718e94cd0c775282e031a0088f9a1d5cace52316c5c6a7b7e74e93"),
    "mo_tivi": ("mở tivi", "ffc1a08236d0750f1fde17d3d534c05385972d6a87debff8efe6cf221f969743"),
    "tat_tivi": ("tắt tivi", "d49f6b29ad53ea24d13ab946b294f9a97480fe2df24996e2e5035ddfcb6b7480"),
    "tat_email": ("tắt email", "5cd0ef7137c01153c25af63feb75dcc410281f608cf00d1185189df6204cd416"),
}

# Additional out-of-scope recordings. Never included in the verifier's training labels.
OUTSIDE = {
    "mo_dieu_hoa": ("mở điều hòa", "b30efba2bb7be32eac6bb110f2c00ee5bdd1bcdac54694baf64f1a187d0fbf23"),
    "tat_dieu_hoa": ("tắt điều hòa", "41f344501f4a0a40ab1801175710cd316b0a9e7797f606a16a5463b607d056ee"),
    "mo_email": ("mở email", "27311e5c6bbc88a7cca08a09f2945a00773d7c37ec038add1971a87074e754a8"),
}


def collect(root, label, digest, *earlier):
    source = root / f"{label}.zip"
    if not source.exists():
        url = f"https://raw.githubusercontent.com/nmnhut/vkyc-data/{REV}/recordings/{label}.zip"
        urllib.request.urlretrieve(url, source)
    with source.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"Checksum mismatch: {label}")
    samples = {}
    with zipfile.ZipFile(source) as z:
        for name in sorted(z.namelist()):
            match = re.fullmatch(rf"{label}/([0-9]{{3}})_[0-9a-f]{{24}}\.wav", name)
            if not match or match[1] in samples:
                continue
            data, rate = sf.read(io.BytesIO(z.read(name)), dtype="int16")
            if rate != 16000 or data.ndim != 1 or not 1 <= len(data) <= 192000:
                continue
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav:
                wav.setparams((1, 2, rate, 0, "NONE", ""))
                wav.writeframes(data.astype("<i2").tobytes())
            if any(prior.get(match[1]) == buf.getvalue() for prior in earlier):
                continue
            samples[match[1]] = buf.getvalue()
    return samples


def build(root, unseen=False, second=False, track=None, outside=False, hold_music=None, fourth=None):
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep recordings outside the repository")
    root.mkdir(parents=True, exist_ok=True)
    clips = {k: collect(root, k, v[1]) for k, v in FILES.items()}
    shared = set.intersection(*(set(c) for c in clips.values()))
    ids = sorted(shared, key=lambda s: hashlib.sha256(s.encode()).digest())
    if len(ids) < 128:
        raise ValueError("Not enough speakers")
    if outside:
        extra = {k: collect(root, k, v[1]) for k, v in OUTSIDE.items()}
        eligible = [s for s in ids[16:176] if all(s in group for group in extra.values())]
        seen = {hashlib.sha256(wav).digest() for group in clips.values() for wav in group.values()}
        outside_pairs(root, eligible[:128], extra, seen)
        return
    if second or track or hold_music or fourth:
        # After a policy change use a different take, from speakers outside both
        # training and the 48-speaker first evaluation. Never replace that evaluation.
        takes = {k: collect(root, k, v[1], clips[k]) for k, v in FILES.items()}
        speakers = [p for p in ids[16:128] if all(p in group for group in takes.values())]
        seen = {hashlib.sha256(wav).digest() for group in clips.values() for wav in group.values()}
        if fourth:
            # New recordings for a paired check after selecting the floor rule.
            # These people can have other takes in earlier reports.
            third = {k: collect(root, k, v[1], clips[k], takes[k]) for k, v in FILES.items()}
            last = {k: collect(root, k, v[1], clips[k], takes[k], third[k]) for k, v in FILES.items()}
            eligible = [p for p in ids[16:128] if all(p in group for group in last.values())]
            if len(eligible) < 32:
                raise ValueError("Insufficient speakers with four distinct takes")
            for prior in (takes, third):
                seen.update(hashlib.sha256(wav).digest() for group in prior.values() for wav in group.values())
            for n in range(2):
                music_pairs(root, eligible[16*n:16*n+16], last, seen, fourth, n+3)
        elif hold_music:
            # Third distinct takes from people outside the 16-speaker music pilot.
            # Other takes from these voices may have been evaluated in earlier batches.
            third = {k: collect(root, k, v[1], clips[k], takes[k]) for k, v in FILES.items()}
            remaining = [p for p in ids[16:128] if p not in speakers[48:64] and
                         all(p in group for group in third.values())]
            if len(remaining) < 32:
                raise ValueError("Insufficient speakers with three distinct takes")
            seen.update(hashlib.sha256(wav).digest() for group in takes.values() for wav in group.values())
            for n in range(2):
                music_pairs(root, remaining[16*n:16*n+16], third, seen, hold_music, n+1)
        elif track:
            for group in takes.values():
                seen.update(hashlib.sha256(group[p]).digest() for p in speakers[:48])
            music_pairs(root, speakers[48:64], takes, seen, track)
        else:
            make_pairs(root, speakers[:48], takes, seen, second=True)
        return
    seen = set()
    batches = [(name, ids[16*i:16*(i+1)], tuple(FILES))
               for i, name in enumerate(("dev", "test1", "test2", "test3"))]
    for i in range(2):
        batches.append((f"off{i+1}", ids[64+32*i:96+32*i], ("tat_nhac", "tat_tivi", "tat_email")))
    if unseen:
        if len(ids) < 176:
            raise ValueError("Not enough unused speakers")
        for _, speakers, labels in batches:
            for speaker in speakers:
                seen.update(hashlib.sha256(clips[key][speaker]).digest() for key in labels)
        make_pairs(root, ids[128:176], clips, seen)
        return
    for split, speakers, labels in batches:
        with zipfile.ZipFile(root / f"{split}.zip", "w") as out:
            for i, speaker in enumerate(speakers):
                for j, key in enumerate(labels):
                    text = FILES[key][0]
                    audio = clips[key][speaker]
                    digest = hashlib.sha256(audio).digest()
                    if digest in seen:
                        raise ValueError("Duplicate audio")
                    seen.add(digest)
                    idx = i*len(labels)+j
                    out.writestr(f"{idx}.wav", audio)
                    out.writestr(f"{idx}.ref", text)
        print(split, len(speakers), "speakers, 96 clips")


def make_pairs(root, speakers, clips, seen, second=False):
    import numpy as np
    from pipeline_samples import encode, noise
    rng = np.random.default_rng(20261231 + int(second))
    if len(set(speakers)) != 48:
        raise ValueError("Need 48 distinct speakers")
    for n in range(3):
        clean = root / f"{'second' if second else 'unseen'}{n+1}.zip"
        noisy = root / f"{'secondnoise' if second else 'noise'}{n+1}.zip"
        if clean.exists() or noisy.exists():
            raise FileExistsError("Refusing to replace a reserved pair")
        with zipfile.ZipFile(clean, "x") as a, zipfile.ZipFile(noisy, "x") as b:
            for i, speaker in enumerate(speakers[16*n:16*(n+1)]):
                for j, key in enumerate(FILES):
                    raw = clips[key][speaker]
                    digest = hashlib.sha256(raw).digest()
                    if digest in seen:
                        raise ValueError("Overlapping recording")
                    seen.add(digest)
                    samples = np.frombuffer(raw[44:], "<i2").astype(float)
                    if not samples.any():
                        raise ValueError("Empty recording")
                    idx = i*len(FILES) + j
                    for target, data in ((a, raw), (b, encode(noise(samples, rng)))):
                        target.writestr(f"{idx}.wav", data)
                        target.writestr(f"{idx}.ref", FILES[key][0])
        print("Reserved pair", n+1, "16 speakers, 96 clips per condition")


def outside_pairs(root, speakers, clips, seen):
    import numpy as np
    from pipeline_samples import encode, noise
    if len(set(speakers)) != 128:
        raise ValueError("Need 128 non-training speakers")
    rng = np.random.default_rng(330715)
    targets = [(root/f"outside{i}.zip", root/f"outsidenoise{i}.zip") for i in range(1, 5)]
    if any(path.exists() for pair in targets for path in pair):
        raise FileExistsError("Use fresh outputs for the outside-command test")
    for j, (clean, noisy) in enumerate(targets):
        with zipfile.ZipFile(clean, "x") as a, zipfile.ZipFile(noisy, "x") as b:
            for n, speaker in enumerate(speakers[j*32:j*32+32]):
                for k, (label, (text, _)) in enumerate(OUTSIDE.items()):
                    wav = clips[label][speaker]
                    digest = hashlib.sha256(wav).digest()
                    if digest in seen:
                        raise ValueError("Duplicate audio")
                    seen.add(digest)
                    voice = np.frombuffer(wav[44:], "<i2").astype(float)
                    if not voice.any():
                        raise ValueError("Silent recording")
                    index = 3*n+k
                    for out, data in ((a, wav), (b, encode(noise(voice, rng)))):
                        out.writestr(f"{index}.wav", data)
                        out.writestr(f"{index}.ref", text)
    print("128 speakers, 384 out-of-scope recordings and 384 paired noisy copies")


def music_pairs(root, speakers, clips, seen, track, holdout=0):
    import numpy as np
    from pipeline_samples import encode, instrumental
    music = instrumental(track)
    if len(set(speakers)) != 16 or len(music) < 12*16000:
        raise ValueError("Need 16 speakers and a background of at least 12 seconds")
    rng = np.random.default_rng(17612 + holdout)
    paths = ([root / f"track{holdout}{suffix}.zip" for suffix in ("", "-10db", "-0db")] if holdout else
             [root / f"music{k}.zip" for k in ("ref", "10", "0")])
    if any(p.exists() for p in paths):
        raise FileExistsError("Refusing to replace reserved recordings")
    rows = []
    for speaker in speakers:
        for key in FILES:
            raw = clips[key][speaker]
            digest = hashlib.sha256(raw).digest()
            if digest in seen:
                raise ValueError("Overlapping recording")
            seen.add(digest)
            voice = np.frombuffer(raw[44:], "<i2").astype(float)
            offset = int(rng.integers(0, len(music)-len(voice)+1))
            bed = music[offset:offset+len(voice)]
            if not voice.any() or not bed.any():
                raise ValueError("Empty signal")
            equal_power = bed * (np.linalg.norm(voice) / np.linalg.norm(bed))
            mixes = []
            for db in (10, 0):
                mix = voice + equal_power * 10**(-db/20)
                mixes.append(encode(mix / max(1., np.max(abs(mix))/32767)))
            rows.append((FILES[key][0], raw, *mixes))
    for column, path in enumerate(paths, start=1):
        with zipfile.ZipFile(path, "x") as z:
            for i, row in enumerate(rows):
                z.writestr(f"{i}.wav", row[column])
                z.writestr(f"{i}.ref", row[0])
    print("16 speakers, 96 matched recordings at original level, 10 dB and 0 dB")


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--unseen", action="store_true")
    mode.add_argument("--second", action="store_true")
    mode.add_argument("--music", type=Path, metavar="WAV")
    mode.add_argument("--outside", action="store_true")
    mode.add_argument("--hold-music", type=Path, metavar="WAV")
    mode.add_argument("--fourth", type=Path, metavar="WAV")
    args = cli.parse_args()
    build(args.lab.resolve() / "vkyc", args.unseen, args.second, args.music, args.outside, args.hold_music, args.fourth)
