"""PC-only unhinted ASR screen. No intent decisions, held-out speech or remote code."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request
import zipfile

import numpy as np
import sherpa_onnx

from cabin import REMOTE, REV, sha
from stream_probe import errors, words


TOKEN_HASH = "f536d03c2e95ebd2930cf0abec88e823bd17d3c1933da7ae6a82db3b80605e15"
CABIN = "doanhlt/cabin-asr-vi-zipformer-offline-"
# The revision and all inference assets are pinned separately. Always use the
# corresponding model card when reviewing rights, not the moving default branch.
MODELS = {
    "r2": (CABIN + "r2", "44c506f1b1fdd4d2d27cfb0a6aa50a658cab1518",
           "cd520bc2208c2e4e8897c7881bcad5742cbdb782535bb2c8369fb4f47adbe8b5",
           "1d1a805f022f81a810758bbc01570b4257f9b21faa39cd70aa3b3781fdcf3f3d",
           "f75810a0694cc91af2b2cf7b2855e65cd60adfed8c61a04f30bd32c49809cb1a"),
    "r3": (CABIN + "r3", "2f38c476eb1ec934d080cd03100e8210bb4e50a8",
           "a4132df2d857d55c8eb6cf14683c624060d5aee0bf8425785bc33753341cbdc2",
           "54b5856ed2184b77bda4af90ba62bbfeaac958320b349039ecdb38486942f596",
           "abbcdddbbc6674499a709e1cff4cceb315fbff7f8e7bcf939348ccee2e3efac9"),
    "r4": (CABIN + "r4", REV,
           "0b5d624905c88599136186fe26468d577baf852871e23541e2f85daf0b14fbbf",
           "9d4615fce4777dc7a225f266c5b3ec992706c12c35c4cecc28d67ec54ce22cc7",
           "757c0432dcffd92990d75f9c87b5eae5e9ec83a1405f3fcddf4ec1ff7dc36cbd"),
    "pilot": ("doanhlt/cabin-sherpa-vi-distill-pilot1", "3e192b39e215d6ebe0ce24057f5dc704bcb49150",
              "55f971e63cd9c2ea3c601cfe367c2bf4875bc6bad08dcc2f924a7168a64d2e52",
              "87ddbf32259e7843072c5fd6545bb719847db2e41641e5f2ec4e222aee8cc439",
              "1288270312c11f2eac0ba81784d15cd71f5596e3257eaa7ae137e323064310de"),
    "g15": ("g-group-ai-lab/gipformer1.5-68M-rnnt", "dd9227dcd8705c13f33bdbe59728d546ab94480f",
            "b528768939c7711a889be81a718ea7f2ee50d0d2d384d53f399e15b44bd9408c",
            "e0a156b5454722a524230f9e35d5d928cfcdd3723437b418e5bd5e04f1c3a101",
            "12636559d135315f002a1e1b477077d415e888477378db0fd450aee5b21ac551"),
    "g4": ("TuanPhat/GipFormer-1.5-LifeMate-v4", "ffa0a22051c6fef1216222d2bad411bedc696a54",
           "dc744bea51978970fa9e195d261201e59fe36e820c63e297f60933b29308a91a",
           "6825a2bf8fc3592ab6efe165abb29f774a5ce50dc955000f0cd5cf8c0dc4296c",
           "338a9f62aa7110c570d2d64b1cd86d9b47f6f0112b43a6682aacbd554b7f4d9b"),
    "g3": ("UnternAI/gipformer-v3-vi-zac2026", "0c3229b9854d8577f4ba1a9fd9a5c8aeed09c8b5",
           "21de314a950f53f84db3de9ddc4337a3819e093f0a0e1924ea04a79609de34ca",
           "ca7a4942042f9877c71f0a5e6f03df064c194d3877adbef2caf59c5e1fe6e635",
           "3d730d54120215c422cb99a7c032a6dd09b74b5f66311ec460a63af9798f5f32"),
}


def prepare(root, model):
    source, revision, *hashes = MODELS[model]
    folder = root / ("cabin-" + model if source.startswith("doanhlt/") else model)
    folder.mkdir(exist_ok=True)
    paths = []
    for (local, remote), expected in zip(REMOTE.items(), hashes + [TOKEN_HASH], strict=True):
        if source.startswith("doanhlt/"):
            remote = "package/" + remote
        else:
            remote = local.removeprefix("r4-")
            if model != "g3":
                remote = remote.replace(".onnx", ".int8.onnx")
        path = folder / local.replace("r4-", model + "-")
        if not path.exists():
            url = f"https://huggingface.co/{source}/resolve/{revision}/{remote}"
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                download = Path(tmp) / path.name
                with urllib.request.urlopen(url, timeout=120) as data, download.open("xb") as f:
                    shutil.copyfileobj(data, f)
                if sha(download) != expected:
                    raise ValueError("Unexpected model download")
                download.replace(path)
        if sha(path) != expected:
            raise ValueError("Unexpected local weights")
        paths.append(str(path))
    return paths


def screen(root, model, paths):
    encoder, decoder, joiner, tokens = paths
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=encoder, decoder=decoder, joiner=joiner, tokens=tokens,
        num_threads=1, decoding_method="modified_beam_search", max_active_paths=16)
    targets = ("mở nhạc", "tắt nhạc", "dừng nhạc")
    for name in ("vkyc/dev.zip", "real-stop/pause.zip", "field/pilot.zip",
                 "pairs/eval.zip", "negative/eval.zip"):
        path = root / name
        if not path.exists() and name == "real-stop/pause.zip":
            continue
        exact = total = distance = rivals = 0
        matches = Counter()
        with zipfile.ZipFile(path) as archive:
            count = len(archive.namelist()) // 2
            for i in range(count):
                x = np.frombuffer(archive.read(f"{i}.wav")[44:], "<i2").astype("f") / 32768
                stream = rec.create_stream()
                stream.accept_waveform(16000, np.pad(x, (1600 if len(x) <= 32000 else 0, 0)))
                rec.decode_stream(stream)
                pred = words(stream.result.text)
                ref = words(archive.read(f"{i}.ref").decode("utf-8-sig"))
                total += len(ref)
                distance += errors(ref, pred)
                if pred == ref:
                    exact += 1
                    matches[" ".join(ref)] += 1
                elif " ".join(ref) not in targets and " ".join(pred) in targets:
                    rivals += 1
        yield dict(model=model, group=name.split("/")[0], clips=count, exact=exact,
                   words=total, errors=distance, playExact=matches[targets[0]],
                   offExact=matches[targets[1]], pauseExact=matches[targets[2]],
                   otherAsShortMusic=rivals, inputSha=sha(path), revision=MODELS[model][1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("models", choices=MODELS, nargs="+")
    args = parser.parse_args()
    root = args.lab.resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Use a lab outside the checkout")
    writer = None
    for model in args.models:
        for row in screen(root, model, prepare(root, model)):
            if writer is None:
                writer = csv.DictWriter(sys.stdout, row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            sys.stdout.flush()
