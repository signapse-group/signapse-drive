"""VN-SLU research replay. Read local source files, never ship identities or commands."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import unicodedata
import zipfile

from pipeline_report import from_folder, parse


LABELS = {
    "train": "5be44a8b85867ac5cbee7fd1b3dadfacb2da70d99b348a2060137fb3bd7576d9",
    "dev": "0ca254e970cead1cba81e48c80882bd11f9e599982ed57296546edf8ad2097ea",
    "test": "920b1a31acebe04668153a74ea43d19f02c01c45141f4971ffc2b8fd5292b36c",
}
CALL = "trợ lý ơi"


def kind(text):
    text = " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text.lower())))
    if text.startswith(CALL + " "):
        return "call"
    if " " + CALL + " " in " " + text + " ":
        return "embedded"
    if text.startswith("trợ lý "):
        return "rival"
    if " trợ lý " in " " + text + " ":
        return "other"
    return None


def selected(root):
    rows = []
    for split, expected in LABELS.items():
        data = (root / (split + ".jsonl")).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Different VN-SLU label version")
        for line in data.splitlines():
            if not line.strip():
                continue
            entry = json.loads(line)
            tag = kind(entry["sentence"])
            if tag:
                rows.append((entry["file"], tag, split))
    if len(rows) != 312 or len({row[0] for row in rows}) != len(rows):
        raise ValueError("Incomplete or duplicate source")
    return rows


def order(n):
    if not 1 <= n <= 4:
        raise ValueError("Unknown batch")
    sizes = dict(call=28, embedded=11 if n <= 2 else 10, rival=12 if n <= 2 else 13, other=27)
    tags = [tag for tag in sizes for _ in range(sizes[tag])]
    return [tags[i] for i in sorted(range(len(tags)), key=lambda i: hashlib.sha256(f"{n}/{i}".encode()).digest())]


def plan(rows):
    queues = {}
    for idx, (name, tag, split) in enumerate(rows):
        # All original dev and test items are in the second half. The annotations
        # do not supply a speaker split. Never call it a speaker-disjoint test.
        queues.setdefault(tag, []).append((split != "train", hashlib.sha256(name.encode()).digest(), idx))
    for queue in queues.values():
        queue.sort(reverse=True)
    for n in range(1, 5):
        ids = [queues[tag].pop()[-1] for tag in order(n)]
        if n <= 2 and any(rows[i][2] != "train" for i in ids):
            raise ValueError("Non-training prompt in development")
        yield n, ids
    if any(queues.values()):
        raise ValueError("Unassigned recordings")


def create(root, audio):
    import numpy as np
    import soundfile as sf
    from pipeline_samples import encode, noise
    folder = root / "vnslu"
    rows = selected(folder)
    seen = set()
    rng = np.random.default_rng(330917)
    with zipfile.ZipFile(root / "wake/eval.zip") as enrollment:
        templates = [(name, enrollment.read(name)) for name in ("0.wav", "0.ref", "1.wav", "1.ref")]
    if any((folder / f"{group}{n}.zip").exists() for n in range(1, 5) for group in ("calls", "noise")):
        raise FileExistsError("Preserve existing VN-SLU fixtures")
    for n, ids in plan(rows):
        with zipfile.ZipFile(folder / f"calls{n}.zip", "x") as clean, \
                zipfile.ZipFile(folder / f"noise{n}.zip", "x") as noisy:
            for archive in (clean, noisy):
                for name, data in templates:
                    archive.writestr(name, data)
            for i, index in enumerate(ids, start=2):
                samples, rate = sf.read(io.BytesIO(audio(index, rows[index][0])), dtype="int16")
                if rate != 16000 or samples.ndim != 1 or not 320 <= len(samples) <= 192000 or not samples.any():
                    raise ValueError("Invalid source recording")
                digest = hashlib.sha256(samples.astype("<i2").tobytes()).digest()
                if digest in seen:
                    raise ValueError("Duplicate waveform")
                seen.add(digest)
                # Annotations used only to score a keyword. Never transfer the
                # original reference sentence, source file name or utterance ID.
                tag = CALL if rows[index][1] == "call" else "khác"
                for archive, x in ((clean, samples), (noisy, noise(samples.astype(float), rng))):
                    archive.writestr(f"{i}.wav", encode(x))
                    archive.writestr(f"{i}.ref", tag)
        print("Wake pair", n, "28 prefix, 50 non-prefix")


def build(root):
    folder = root / "vnslu"
    with zipfile.ZipFile(folder / "data.zip") as source:
        files = [f for f in source.infolist() if f.filename.endswith(".wav")]
        mapping = {Path(f.filename).name: f for f in files}
        if len(mapping) != len(files):
            raise ValueError("Ambiguous archive names")

        def audio(_, name):
            entry = mapping[name]
            if entry.file_size > 524288:
                raise ValueError("Unexpected source format")
            return source.read(entry)

        create(root, audio)


def report(folder):
    for meta in from_folder(folder):
        match = re.fullmatch(r"vnslu-(calls|noise)([1-4])-vi-.*", meta["batch"])
        if not match or meta["route"] != "WAKE" or meta["commands"] or not meta["enrollmentSha"]:
            raise ValueError("Expected only VN-SLU keyword batches")
        number = int(match[2])
        tags = order(number)
        cases = parse(folder / (meta["batch"] + ".txt"))[-1]
        if len(cases) != len(tags) or any(row["keyword"] != (tag == "call") for row, tag in zip(cases, tags)):
            raise ValueError("Missing or reordered VN-SLU annotations")
        for tag in ("call", "embedded", "rival", "other"):
            part = [row for row, group in zip(cases, tags) if group == tag]
            yield dict(batch=meta["batch"], split="dev" if number <= 2 else "check",
                       condition="original" if match[1] == "calls" else "noise10",
                       model=meta["model"], profile=meta["profile"], group=tag, count=len(part),
                       durationMs=sum(int(r["durationMs"]) for r in part),
                       missedVad=sum(r["segments"] == "0" for r in part),
                       splitVad=sum(int(r["segments"]) > 1 for r in part),
                       asrCalls=sum(int(r["asrUs"]) > 0 for r in part),
                       extraCandidates=sum(r.get("onsetCandidate") == "true" for r in part),
                       wakeWallUs=sum(int(r["wakeUs"]) for r in part),
                       detected=sum(r["wakeVerified"] for r in part),
                       unexpected=sum(r["wakeVerified"] and not r["keyword"] for r in part),
                       actions=sum(r["unsafe"] for r in part), apk=meta["apk"], inputSha=meta["inputSha"],
                       enrollmentSha=meta["enrollmentSha"], reportSha=meta["reportSha"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode", choices=("prepare", "report"))
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    if args.mode == "prepare":
        lab = args.folder.resolve()
        if lab.is_relative_to(Path(__file__).resolve().parents[1]):
            cli.error("Keep recordings outside the repository")
        build(lab)
    else:
        results = list(report(args.folder))
        writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
        if any(row["unexpected"] or row["actions"] for row in results):
            sys.exit("Unexpected human wake or action")
