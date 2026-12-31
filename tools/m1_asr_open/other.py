"""Offline VietASR INT8 and Moonshine Streaming Tiny VI FP32 adapters.
Use static model assets without SDK, Python model code or optional VAD.
"""
import hashlib
import json
import os
from pathlib import Path

for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"

import numpy as np

SOURCE = "https://huggingface.co/dangvansam/viet-asr"
REVISION = "fe418359e096585707032c023cb4c0b0ff67f43e"
PINS = {
    "encoder.int8.onnx":"571b7801b887b1ec65630ef3adcf6c3fed610ccdaf4b8c4f8af9d2bbe558331d",
    "decoder.int8.onnx":"7158b5a057fc56a03df5a95ebc5307d5a58bd67c3180b80c4068056104a9d41c",
    "joiner.int8.onnx":"857ed7495ac0d7b109fe881a45ed56e0b54de279adc35c9364bfc721358f599a",
    "tokens.txt":"bcf511255ff5a63c6572885accac84265203fba0be304b7243cb912c3975d1e4",
}
MOON_SOURCE = "https://huggingface.co/moonshine-ai/moonshine-streaming-tiny-vi"
MOON_REV = "66db8154425c307c38264b3682120344201e913d"
MOON_EXPORT = "https://huggingface.co/Masterx/moonshine-streaming-tiny-vi-ONNX"
MOON_EXPORT_REV = "5017bd36a6df3a06b48e4edd05b24ff2057d7e2b"
MOON_PINS = {
    "tokenizer.json":"7128ac7f18295813409ebe117ed04236f6f1e948c2c2e7466ce3a81cbebf3fc5",
    "LICENSE":"900a19045a6ed6c9f534f3e942794d810002598c363fc5dd8b46ad1acbb4666f",
    "streaming_config.json":"804fd1482de8f454c7a4ff52d0546bf01e664f29a7e1865f4b33ba1bd98cf668",
    "frontend.onnx":"0219dc78b25dd8ac77ffedebe2baa5129ca1c97a48a76f343eaab50a13a0e46d",
    "encoder.onnx":"2b70100edeaa5321798b0fbd349cf92c3f8af028db4a83b6268fca2c0a6784b7",
    "adapter.onnx":"124ce3057f8c2f07d7a37c51a68f5cfbaaa4b029c2b55f6a727020d57c22fc46",
    "cross_kv.onnx":"e66845825e3c727d388710e28d43e3787ef954a53ad1dce28ed10fc106370b84",
    "decoder_kv.onnx":"6628ccde4293245aa90b9653cfc3ec6e14c23fc92d1d7c1b0e6886b4fa139931",
}
VARIANTS = ("vietasr", "vietasr-greedy", "moonshine")


def folder(lab: Path, name="vietasr") -> Path:
    root = lab.resolve()
    directory = (root/"research-asr-open/other"/name).resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[2]) or not directory.is_relative_to(root):
        raise ValueError("Use external Lab storage")
    return directory


def verify(path: Path, pins=PINS):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != pins[path.name]:
            raise ValueError("ASR checksum mismatch: "+path.name)


def prepare(lab: Path):
    """Optional cold setup. Only pinned static assets, never fetched by load()."""
    import shutil
    from tempfile import TemporaryDirectory
    from urllib.request import urlopen

    for family,pins in [("vietasr",PINS),("moonshine",MOON_PINS)]:
        directory=folder(lab,family)
        directory.mkdir(parents=True,exist_ok=True)
        for name in pins:
            target=directory/name
            if target.exists():
                verify(target,pins)
                continue
            if family=="vietasr":
                url=f"{SOURCE}/resolve/{REVISION}/int8/{name}"
            elif name=="tokenizer.json":
                url=f"{MOON_SOURCE}/resolve/{MOON_REV}/{name}"
            else:
                url=f"{MOON_EXPORT}/resolve/{MOON_EXPORT_REV}/{name}"
            with TemporaryDirectory(dir=directory) as tmp:
                local=Path(tmp)/name
                with urlopen(url,timeout=120) as src, local.open("xb") as out:
                    shutil.copyfileobj(src,out)
                verify(local,pins)
                with local.open("rb") as src,target.open("xb") as out:
                    shutil.copyfileobj(src,out)


def moonshine(lab: Path):
    """Five static ONNX graphs, one utterance per call. No custom operators."""
    import onnxruntime as ort
    model=folder(lab,"moonshine")
    for name in MOON_PINS:
        verify(model/name,MOON_PINS)
    cfg=json.loads((model/"streaming_config.json").read_text(encoding="utf8"))
    tok=json.loads((model/"tokenizer.json").read_text(encoding="utf8"))
    vocab={v:k for k,v in tok["model"]["vocab"].items()}
    special={t["id"] for t in tok["added_tokens"] if t["special"]}
    pieces={i:(bytes([int(word[3:5],16)]) if word.startswith("<0x") and len(word)==6
               else word.replace("▁"," ").encode("utf8")) for i,word in vocab.items()}
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=opt.inter_op_num_threads=1
    opt.enable_cpu_mem_arena=False
    opt.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    def graph(key):
        file=key+".onnx"
        return ort.InferenceSession(str(model/file),opt,providers=["CPUExecutionProvider"])
    front,enc,adapt,kv,decoder=map(graph,("frontend","encoder","adapter","cross_kv","decoder_kv"))

    def transcribe(audio: np.ndarray) -> str:
        x=np.ascontiguousarray(audio,dtype="f")
        if x.ndim!=1 or not np.isfinite(x).all() or len(x)>4096*320:
            raise ValueError("Expected one finite 16 kHz mono utterance within the model limit")
        if not x.size:
            return ""
        states={name:np.zeros(shape,np.int64 if name in ("sample_len","frame_count") else np.float32)
                for name,shape in cfg["frontend_state_shapes"].items()}
        states["audio_chunk"]=np.pad(x,(0,(-len(x))%640))[None]
        features,=front.run(["features"],states)
        encoded,=enc.run(None,{"features":features})
        memory,=adapt.run(None,{"encoded":encoded,"pos_offset":np.zeros(1,np.int64)})
        k,v=kv.run(None,{"memory":memory})
        empty=np.zeros((cfg["depth"],1,cfg["nheads"],0,cfg["head_dim"]),np.float32)
        args={"out_k_cross":k,"out_v_cross":v,"k_self":empty,"v_self":empty}
        current=cfg["bos_id"]
        result=[]
        for _ in range(int(len(x)*6.5/16000)+2):
            args["token"]=np.array([[current]],dtype=np.int64)
            logits,args["k_self"],args["v_self"]=decoder.run(["logits","out_k_self","out_v_self"],args)
            current=int(np.argmax(logits[0,-1]))
            if current==cfg["eos_id"]:
                break
            if current not in special:
                result.append(pieces[current])
        return b"".join(result).decode("utf8",errors="replace").removeprefix(" ")
    return transcribe


def load(lab: Path, variant: str):
    if variant=="moonshine":
        return moonshine(lab)
    if variant not in VARIANTS:
        raise ValueError("Unknown variant: "+variant)
    import sherpa_onnx
    if sherpa_onnx.__version__ != "1.13.8":
        raise ValueError("Use sherpa-onnx 1.13.8 for the Lab benchmark")
    model = folder(lab)
    for name in PINS:
        verify(model/name)
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(model/"encoder.int8.onnx"), decoder=str(model/"decoder.int8.onnx"),
        joiner=str(model/"joiner.int8.onnx"), tokens=str(model/"tokens.txt"),
        decoding_method="greedy_search" if variant.endswith("-greedy") else "modified_beam_search",
        num_threads=1, max_active_paths=4, provider="cpu")

    def transcribe(audio: np.ndarray) -> str:
        samples = np.ascontiguousarray(audio, dtype="f")
        if samples.ndim!=1 or not np.isfinite(samples).all():
            raise ValueError("Expected finite mono samples at 16 kHz")
        if not samples.size:
            return ""
        stream=rec.create_stream()
        stream.accept_waveform(16000,samples)
        rec.decode_stream(stream)
        return stream.result.text.strip()

    return transcribe


def smoke(lab: Path, variants=VARIANTS):
    import gc
    import soundfile as sf
    import time
    for variant in variants:
        t=time.perf_counter()
        decode=load(lab,variant)
        load_ms=round(1000*(time.perf_counter()-t))
        hits=0
        for i in range(7):
            x,sr=sf.read(lab/f"neural/clips/{i}.wav",dtype="float32")
            if sr!=16000:
                raise ValueError("Unverified sample rate")
            hits+=bool(decode(x))
        print(variant,"loaded ms",load_ms,"non-empty results",hits,"/7",flush=True)
        if not hits:
            raise ValueError("No recognized speech")
        del decode
        gc.collect()


if __name__=="__main__":
    import argparse
    import ctypes
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("--prepare",action="store_true", help="Fetch and verify missing static data")
    cli.add_argument("--variant",choices=VARIANTS, help="Limit smoke test to a single variant")
    args=cli.parse_args()
    if os.name=="nt":
        k=ctypes.WinDLL("kernel32")
        h=ctypes.c_void_p(-1)
        mask=ctypes.c_size_t(1<<min(6,(os.cpu_count() or 1)-1))
        if not k.SetPriorityClass(h,0x40) or not k.SetProcessAffinityMask(h,mask):
            raise OSError("Cannot limit CPU")
    if args.prepare:
        prepare(args.lab)
    smoke(args.lab,[args.variant] if args.variant else VARIANTS)
