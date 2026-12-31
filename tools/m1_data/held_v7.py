"""V7 ASR-only held-out diagnostics. No raw samples, words or IDs in reports."""
from fosd import ROOT, V6, V5, PIN, load, resample, words, errors, sha, yield_to_emulator
from fleurs import HASHES
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import zipfile
import numpy as np
import soundfile as sf

TRAIN_TSV = "c714df11001942e0d1b3a00c0928828b30beb2e6331786032f7bf75d8ff88563"
OLD_TEST = "5b7eaaca032aaaa435c7de156f8996bef1397c3cf991159c6be2f766937a50d6"
NEW_FOSD = "ee3e72834ed8de42bd2b530eb0a44bd24dd1d04ae670a5508ea1afbd930fef6f"
FLEURS_INPUT = "9d4bf394ebae68950a14b4dba7038b1435070780d6f737427e591db98716d8fb"
FOSD_INPUT = "c5d1bc7fbaf253110642c4b5406813c406e399706a4e75d744c600553255ff46"
PATTERNS = {
    "addressTerms":r"\b(số nhà|địa chỉ|nhà số|số \d+|phường|quận|hẻm|ngõ)\b",
    "transport":r"\b(đường|phố|sân bay|giao thông|tàu|xe|khoảng cách|lái)\b",
    "digits":r"\d",
    "audioVerb":r"\b(âm nhạc|nhạc|tắt|mở|phát)\b",
    "negation":r"\b(không|chưa|đừng|hủy)\b",
}


def checked(path, digest):
    yield_to_emulator()
    if sha(path) != digest:
        raise ValueError(f"Changed asset {path.name}")
    return path


def key(ref):
    return " ".join(words(ref))


def fosd(root):
    seen, transcripts = set(), set()
    for subdir, name, digest in [("research-data-v6","manifest-v2.json",PIN),
                                 ("research-data-v7","manifest-v7.json",NEW_FOSD)]:
        directory = root/subdir
        if directory.resolve().parent != root:
            raise ValueError("Unverified source folder")
        data = json.loads(checked(directory/name, digest).read_text(encoding="utf-8-sig"))
        for row in data:
            clip = checked(directory/f"clip-{row['index']}.mp3",row["sha256"])
            raw = resample(*sf.read(clip,dtype="float32"))
            pcm = hashlib.sha256(raw.tobytes()).digest()
            label = key(row["reference"])
            if pcm in seen or (digest == NEW_FOSD and label in transcripts):
                raise ValueError("Duplicate FOSD recording or prompt")
            seen.add(pcm)
            transcripts.add(label)
            if digest == NEW_FOSD:
                yield row["group"],row["reference"],raw


def fleurs(root):
    # Exclude every dev and train prompt, plus lab's existing 48 test prompts.
    excluded, text = set(), set()
    for split, digest in (("train", TRAIN_TSV),("dev",HASHES["dev"][0])):
        for row in checked(root/f"{split}.tsv",digest).read_text(encoding="utf8").splitlines():
            uid, _, _, ref, *_ = row.split("\t")
            excluded.add(uid)
            text.add(key(ref))
    old_pcm = set()
    with zipfile.ZipFile(checked(root/"test.zip",OLD_TEST)) as z:
        for i in range(48):
            text.add(key(z.read(f"{i}.ref").decode("utf-8-sig")))
            old_pcm.add(hashlib.sha256(z.read(f"{i}.wav")[44:]).digest())
    tsv, archive = HASHES["test"]
    rows = [s.split("\t") for s in checked(root/"test.tsv",tsv).read_text(encoding="utf8").splitlines()]
    chosen = {}
    for group, pattern in PATTERNS.items():
        count = 0
        for uid,name,_,ref,_,length,_ in rows:
            if uid not in excluded and key(ref) not in text and re.search(pattern,ref.lower()):
                chosen[name] = (group, ref, int(length))
                excluded.add(uid)
                text.add(key(ref))
                count += 1
                if count == 6:
                    break
    with tarfile.open(checked(root/"test.tar.gz",archive),"r|gz") as tar:
        for fn in tar:
            name = Path(fn.name).name
            if not fn.isfile() or name not in chosen:
                continue
            yield_to_emulator()
            group, ref, length = chosen.pop(name)
            x, rate = sf.read(io.BytesIO(tar.extractfile(fn).read()), dtype="float32")
            if rate!=16000 or x.ndim!=1 or len(x)!=length:
                raise ValueError("Invalid original audio")
            digest = hashlib.sha256((x.clip(-1,1)*32767).round().astype("<i2").tobytes()).digest()
            if digest in old_pcm:
                raise ValueError("FLEURS clip overlap")
            old_pcm.add(digest)
            yield group, ref, x
    if chosen:
        raise ValueError("Incomplete test archive")


def evaluate(root, source, variant):
    folder = root/"research-data-v7"
    if root.is_relative_to(ROOT) or folder.resolve().parent != root:
        raise ValueError("Use external Lab")
    yield_to_emulator()
    stream = fleurs(root) if source == "fleurs" else fosd(root)
    # Pin the ordered data and label set before decoding.
    clips = list(stream)
    signature = hashlib.sha256()
    for group, ref, x in clips:
        signature.update(hashlib.sha256((group+"\t"+ref).encode()).digest())
        signature.update(hashlib.sha256(x.astype("<f4").tobytes()).digest())
    pin = signature.hexdigest()
    if pin != {"fleurs": FLEURS_INPUT, "fosd": FOSD_INPUT}[source]:
        raise ValueError("Different samples or labels")
    print(source, pin, len(clips), sum(len(x) for _,_,x in clips)/16000, file=sys.stderr)
    yield_to_emulator()
    engine = load(root,variant)
    stats = {}
    for i,(group,ref,x) in enumerate(clips):
        tokens = words(ref)
        noise = np.random.default_rng(745000+i).standard_normal(len(x)).astype("f")
        noise *= np.linalg.norm(x)/np.linalg.norm(noise)/np.sqrt(10)
        for mode,a in (("clean",x),("noise10",x+noise)):
            yield_to_emulator()
            s = engine.create_stream()
            s.accept_waveform(16000,np.pad(a,(1600 if len(a)<=32000 else 0,0)))
            engine.decode_stream(s)
            got = words(s.result.text)
            entry = stats.setdefault((mode,group),dict.fromkeys("cases samples words errors exact musicError".split(),0))
            entry["cases"] += 1
            entry["samples"] += len(a)
            entry["words"] += len(tokens)
            entry["errors"] += errors(tokens,got)
            entry["exact"] += int(tokens==got)
            entry["musicError"] += int(tokens!=got and " ".join(got) in {"mở nhạc","tắt nhạc","dừng nhạc"})
    for (mode,group), entry in sorted(stats.items()):
        yield dict(source=source,model=variant,mode=mode,group=group,**entry,inputSha=pin,joinerSha=V6 if variant=="V6" else V5)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("source",choices=["fleurs","fosd"])
    cli.add_argument("--variant",choices=["V5","V6"],default="V6")
    args=cli.parse_args()
    rows=list(evaluate(args.lab.resolve(),args.source,args.variant))
    writer=csv.DictWriter(sys.stdout,list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
