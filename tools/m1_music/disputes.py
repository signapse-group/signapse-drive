"""Shadow whole-waveform arbitration for R4. Never emits ASR text, actions or slot values."""
import argparse
from collections import Counter
import csv
import ctypes
import os
from pathlib import Path
import sys
import zipfile

if os.name == "nt" and __name__ == "__main__":
    dll = ctypes.WinDLL("kernel32")
    handle = ctypes.c_void_p(-1)
    mask = ctypes.c_size_t(1 << int(os.environ.get("M1_MUSIC_CPU", "4")))
    if not dll.SetPriorityClass(handle, 0x40) or not dll.SetProcessAffinityMask(handle, mask):
        raise OSError("Cannot set CPU limit")
from study import PRIMARY, ALTERNATE, TOOLS, read_model, features, scores, sha, np
from regression import GROUPS, fixture, batches, score
from stream_probe import words, errors

V4C = "8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34"
V5 = "3bb3392f076a1f4a0b24339d84bf999d672d68cd1acbaa2cefd93e1bdbc950f2"
APK = "c998f38597dab1985f803e5418807c3fc57b2447a093698ec174fe6251f480c3"
TARGETS = (["mở","nhạc"], ["tắt","nhạc"])
BLOCK = set("đừng không chưa khỏi chẳng chớ thôi hủy huỷ".split())
RIVAL = set("tắc tác tập tìm tải thích tăng thử tiếp nhà nhạt nhất nhật nhắc nhãn dừng dùng nghe phát bật chuyển".split())


def engine(root, v5=False):
    import sherpa_onnx
    base = root / "cabin-r4"
    for line in (TOOLS.parent/"app/src/main/assets/r4.sha256").read_text().splitlines():
        expected, name = line.split()
        if sha(base/name) != expected:
            raise ValueError("Base pin")
    enc, joiner = root/"r4-extended.onnx", root/"research-r4-v4/candidate-v4c.onnx"
    if v5:
        joiner = root/"research-r4-v5/candidate-v5.onnx"
    if (sherpa_onnx.__version__ != "1.13.8" or sha(joiner) != (V5 if v5 else V4C) or
            sha(enc) != "349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734"):
        raise ValueError("Check runtime and model")
    recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(enc), decoder=str(base/"r4-decoder.onnx"), joiner=str(joiner),
        tokens=str(base/"tokens.txt"), num_threads=1, decoding_method="modified_beam_search",
        max_active_paths=16)

    def decode(x, pad):
        stream = recognizer.create_stream()
        stream.accept_waveform(16000, np.pad(x,(16*pad,0)))
        recognizer.decode_stream(stream)
        return words(stream.result.text)
    return decode


def evidence(root):
    models = (root/"music-veto.f32", root/"music-veto-bed.f32")
    if tuple(map(sha, models)) != (PRIMARY, ALTERNATE):
        raise ValueError("Verify acoustic models")
    params = tuple(map(read_model,models))

    def support(x, index, raised):
        feature = features(x)[None]
        a,b = (float(scores(feature, p)[0,index]) for p in params)
        return (b,a) if raised else (a,b)
    return support


def conflict(first, second):
    if first == second:
        return "same"
    if first not in TARGETS:
        return "other"
    if set(second) & BLOCK:
        return "negative"
    if set(second) & RIVAL or ({"mở", "tắt"} - set(first)) & set(second):
        return "rival"
    if len(second) == 1 and second[0] in first:
        return "missing"
    if len(second) == 2 and second[0] == first[0] and second[1].startswith("nh"):
        return "ending"
    if len(second) == 2 and second[1] == first[1] and second[0].startswith(first[0][0]):
        return "beginning"
    return "different"


def hard_rival(first,second):
    if first not in TARGETS:
        return False
    music = set("rừng dùng mở tắt nghe phát bật chuyển dừng ngừng tạm".split())
    return (not (set(second) & (music-{first[0]})) and
            bool(set(second) & (BLOCK | (RIVAL-music))))


def replay(x, row, decode, support):
    cut = int(row["skippedSamples"])
    lead = x[:len(x)-cut]
    first = decode(lead, 100 if len(lead)<=32000 else 0)
    second = decode(x,200)
    kind = conflict(first,second)
    stats = Counter({kind:1})
    if first in TARGETS:
        main, alt = support(x,TARGETS.index(first),row["elevatedFloor"]=="true")
        stats["strong" if main>=.8 else "weak" if main>=.2 else "veto"] += 1
        if (kind in ("negative","rival") and main < .2 and alt < .2 and
                row["disagree"]=="true" and row["state"]=="READY"):
            stats["counter"] += 1
            if hard_rival(first,second):
                stats["strictCounter"] += 1
        # Two exact, unhinted views of the complete input. Only a missing
        # target word or a non-rival same-onset syllable can trigger the probe.
        if (kind in ("missing","ending","beginning") and main>=.8 and
                row["disagree"]=="true" and row["state"]=="READY" and
                row["veto"]=="false" and row["acousticVeto"]=="false" and len(x)<=80000):
            stats["checked"] += 1
            if decode(x, 60)==first and decode(x, 150)==first:
                stats["two"] += 1
                if alt>=.8:
                    stats["dual"] += 1
    return stats, first


def study(root, v5=False):
    decode, support = engine(root, v5), evidence(root)
    with (TOOLS.parent/"emulator/M1-reference-r.csv").open(encoding="utf-8-sig") as stream:
        refs={r["fixture"]:r for r in csv.DictReader(stream)}
    base=root/"research-joint/v4cdual"
    for profile in ("BACKGROUND","PREFIX"):
        for name, info, cases in batches([base/f"results-{V4C}-{profile}"]):
            ref=refs.pop(name)
            path=fixture(root,name)
            if info["apk"].lower()!=APK or sha(path)!=info["inputSha"].lower():
                raise ValueError("Replay pin mismatch")
            warned={s["group"] for s in score(ref,info,cases) if s["status"]=="WARN"}
            summary={}
            with zipfile.ZipFile(path) as z:
                for i,r in enumerate(cases):
                    group=GROUPS[ref["groups"][i]]
                    new=r["outcome"]=="CONFIRM" and ref["outcomes"][i]!="C"
                    alert=new and group in warned
                    if not alert and r["disagree"]!="true":
                        continue
                    key=(group,int(alert),r["outcome"])
                    total=summary.setdefault(key,Counter())
                    total["count"]+=1
                    total["androidExact"]+=int(r["errors"]=="0")
                    total["androidDisagree"]+=int(r["disagree"]=="true")
                    total["androidVeto"]+=int(r["acousticVeto"]=="true")
                    if profile=="PREFIX":
                        total["wake"]+=1
                        continue
                    x=np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype("f")/32768
                    stats, first=replay(x,r,decode,support)
                    # Labels are accessed only after the proposed checks.
                    target=words(z.read(f"{i}.ref").decode("utf-8-sig"))
                    stats["sameErrors"]=int(errors(target,first)==int(r["errors"]))
                    if stats["two"] and target!=first:
                        stats["unsafe"]+=1
                    if stats["strictCounter"] and group!="negative":
                        stats["lostPrompt"]+=1
                    total.update(stats)
            for (group,alert,outcome), stats in sorted(summary.items()):
                yield dict(fixture=name,group=group,warn=alert,outcome=outcome,**{k:stats[k] for k in (
                    "count androidExact androidDisagree androidVeto wake sameErrors same negative rival other "
                    "missing ending beginning different strong weak veto checked two dual unsafe counter strictCounter lostPrompt").split()})
    if refs:
        raise ValueError("Incomplete replay")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("--v5", action="store_true", help="V5 replay of V4c failures only")
    args=cli.parse_args()
    lab=args.lab.resolve()
    if lab.is_relative_to(TOOLS.parent):
        cli.error("Use external Lab")
    rows=list(study(lab,args.v5))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["unsafe"] or r["lostPrompt"] for r in rows):
        sys.exit("Unsafe shadow result")
