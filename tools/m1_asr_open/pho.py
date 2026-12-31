"""VinAI PhoWhisper Vietnamese INT8 PC adapter. Offline unless --fetch is given.

BSD-3-Clause: https://github.com/VinAIResearch/PhoWhisper/blob/main/LICENSE
The ONNX conversions are by pdnhan, not VinAI. Only the pinned model pair,
vocabulary and generation parameters are consumed. No Python from model hubs.
"""
from pathlib import Path
from typing import Callable
import hashlib
import json
import os
import tempfile

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np

VARIANTS = ("tiny", "base", "small")
REVISIONS = {
    "tiny": "94387497e1a2a1e9c2c5803914d7a7163c9ccc07",
    "base": "ef956ddf7eb00756538e1bbe25bea6ca03195f23",
    "small": "9b0cc3c44a701d6107b5ad0052e5546626e41bad",
}
ENC = "encoder_model_quantized.onnx"
DEC = "decoder_model_merged_quantized.onnx"
CFG = "generation_config.json"
TOK = "tokenizer.json"
TOKEN_SHA = "ef1cbdefa54ee88b08dccac83fc994fa69e45988abf0f46fecfeb2e08ac9e306"
PINS = {
    "tiny": {
        ENC: "1136f10145c2f33902f8e7aee46d84ee9d8bb6493224c1c0f3883b5cb80b3721",
        DEC: "5849d47d2fa8655ba9ae3860b12049032cc6cfc8058e5a34b9a91071d18e1901",
        CFG: "a6594ba1304aa2bbdd5da2722055c4997376d2bebbcc55741c8736a02bda5ac2",
        TOK: TOKEN_SHA,
    },
    "base": {
        ENC: "e277fe5bbf55fc434edce192c57b049124805f474687a13396035566904eaddd",
        DEC: "5037ae417dd1b6387d15a0785f567db493bde230ba3f03352a827ff9246c9797",
        CFG: "adaad108fb6c3f2f8366d539747a236096ec5d15cde8b87e8bbc747d0460e478",
        TOK: TOKEN_SHA,
    },
    "small": {
        ENC: "59994c14fb3e9523e1b518ffd2d9eb2152c8c6c8743bf22d8bd8adcb5870ae2f",
        DEC: "c524f278845ec1fdc157f5c0fc6b05a541f90ca11d9f6362c2e63dc78168e09c",
        CFG: "6977c006a77ac93dacd412379d7dfa2376589a4b73e985d8ad9121e04fcbbe1e",
        TOK: TOKEN_SHA,
    },
}


def folder(lab: Path, variant: str) -> Path:
    if variant not in VARIANTS:
        raise ValueError("Unknown PhoWhisper size")
    root = lab.resolve()
    path = (root/"research-asr-open"/"pho"/variant).resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[2]) or not path.is_relative_to(root):
        raise ValueError("Use external Lab storage")
    return path


def verify(path, pin):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != pin:
            raise ValueError(f"Unexpected PhoWhisper asset: {path.name}")


def fetch(lab, variant):
    import urllib.request
    target = folder(lab, variant)
    target.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/pdnhan/PhoWhisper-{variant}-mobile/resolve/{REVISIONS[variant]}"
    for name, pin in PINS[variant].items():
        dest = target/name
        if not dest.exists():
            fixture = "onnx/"+name if name.endswith(".onnx") else name
            with tempfile.TemporaryDirectory(dir=target) as temp:
                partial = Path(temp)/name
                with urllib.request.urlopen(f"{url}/{fixture}", timeout=180) as r, partial.open("xb") as out:
                    while block := r.read(65536):
                        out.write(block)
                        if out.tell() > 200_000_000:
                            raise ValueError("Unexpected file size")
                verify(partial, pin)
                os.link(partial, dest)
        verify(dest, pin)


def mel_filters():
    # Slaney's linear mel spacing below 1 kHz and logarithmic above.
    step = np.log(6.4)/27
    mel = np.linspace(0, 15+np.log(8)/step, 82)
    hz = np.where(mel<15, mel*(1000/15), 1000*np.exp((mel-15)*step))
    f = np.fft.rfftfreq(400, 1/16000)[:, None]
    rising = (f-hz[:-2])/(hz[1:-1]-hz[:-2])
    falling = (hz[2:]-f)/(hz[2:]-hz[1:-1])
    return np.maximum(0, np.minimum(rising, falling))*2/(hz[2:]-hz[:-2])


def features(x, filters, win):
    x = np.asarray(x, dtype="float32")
    if x.ndim != 1 or not 0 < x.size <= 480000 or not np.isfinite(x).all():
        raise ValueError("One finite 16 kHz mono utterance of at most 30 s required")
    padded = np.pad(np.pad(x, (0,480000-len(x))), 200, mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded,400)[::160][:-1]
    # Skip the right-padded all-zero windows. The encoder still receives 3000 frames.
    n = min(3000,(len(x)+359)//160)
    power = np.abs(np.fft.rfft(frames[:n]*win,axis=1))**2
    logmel = np.full((3000,80), -10., dtype="float32")
    logmel[:n] = np.log10(np.maximum(power @ filters, 1e-10))
    np.maximum(logmel, logmel.max()-8, out=logmel)
    return np.ascontiguousarray(((logmel+4)/4).T[None])


def vocabulary(path):
    # Inverse of byte-level BPE, decode the complete byte stream for Vietnamese.
    safe = list(range(33,127)) + list(range(161,173)) + list(range(174,256))
    mapping = {chr(i):i for i in safe}
    for i in range(256):
        if i not in safe:
            mapping[chr(256+len(mapping)-len(safe))] = i
    vocab = json.loads(path.read_text(encoding="utf8"))["model"]["vocab"]
    return {i:bytes(mapping[c] for c in tok) for tok,i in vocab.items() if i<50257}


def load(lab: Path, variant: str) -> Callable[[np.ndarray], str]:
    import onnxruntime as ort
    root = folder(lab,variant)
    for name,pin in PINS[variant].items():
        verify(root/name,pin)
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    def session(name):
        return ort.InferenceSession(str(root/name),options,providers=["CPUExecutionProvider"])
    encoder, decoder = session(ENC), session(DEC)
    vocab = vocabulary(root/TOK)
    config = json.loads((root/CFG).read_text(encoding="utf8"))
    initial = [config["decoder_start_token_id"], config["lang_to_id"]["<|vi|>"],
               config["task_to_id"]["transcribe"], config["no_timestamps_token_id"]]
    if initial != [50258,50278,50359,50363] or config["eos_token_id"] != 50257:
        raise ValueError("Changed prompt")
    cache = {node.name:np.empty((1,node.shape[1],0,64), dtype="float32")
             for node in decoder.get_inputs() if node.name.startswith("past_key_values.")}
    outputs = [o.name for o in decoder.get_outputs()]
    reuse = [name for name in outputs if ".encoder." not in name]
    filters, win = mel_filters(), np.hanning(401)[:-1]

    def recognize(x):
        hidden, = encoder.run(None, {"input_features":features(x,filters,win)})
        feed = dict(cache, encoder_hidden_states=hidden)
        ids, result = initial, []
        for i in range(config["max_length"]-len(initial)):
            feed["input_ids"] = np.asarray([ids],dtype="int64")
            feed["use_cache_branch"] = np.asarray([bool(i)])
            names = reuse if i else outputs
            values = decoder.run(names,feed)
            logits = values[0][0,-1]
            logits[50258:] = -np.inf
            logits[config["suppress_tokens"]] = -np.inf
            if not i:
                logits[config["begin_suppress_tokens"]] = -np.inf
            token = int(logits.argmax())
            if token == 50257:
                break
            result.append(vocab[token])
            ids = [token]
            for name,value in zip(names[1:],values[1:],strict=True):
                feed[name.replace("present.","past_key_values.")] = value
        # Score the entire capped hypothesis even when no EOS was generated.
        return b"".join(result).decode("utf-8",errors="replace").strip()
    return recognize


if __name__=="__main__":
    import argparse
    if os.name=="nt":
        import ctypes
        k = ctypes.WinDLL("kernel32")
        handle = ctypes.c_void_p(-1)
        if not k.SetPriorityClass(handle,0x40) or not k.SetProcessAffinityMask(handle,4):
            raise OSError("Idle worker required")
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("variant", choices=VARIANTS)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch(args.lab,args.variant)
    else:
        import soundfile as sf
        import time
        run = load(args.lab,args.variant)
        for i in range(2):
            x, rate = sf.read(args.lab/f"neural/clips/{i}.wav",dtype="float32")
            if rate != 16000:
                raise ValueError("Unexpected sample rate")
            start=time.perf_counter()
            text = run(x)
            print(args.variant,"synthetic",i,"characters",len(text),"seconds",round(time.perf_counter()-start,3))
