"""Screen immutable V6 FILE replay disagreements. Never issue an action."""
from recovery import Path,sys,batches,fixture,sha,V6,yield_to_emulator,paths,sherpa_onnx,np,words,evidence,TARGETS,csv,zipfile
from recovery_screen import BLOCKED, COMPETING
from regression import GROUPS,score
from collections import Counter
from study import TOOLS

APK="d700a7e0f4261a3abae6c3b878c3baea58dc6980c106bbe25870e40103c32a35"
EXT="349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734"


def engine(lab):
    yield_to_emulator()
    _,m=paths(lab)
    encoder=lab/"r4-extended.onnx"
    joiner=lab/"research-r4-v6/candidate-v6.onnx"
    if sha(encoder)!=EXT or sha(joiner)!=V6 or sherpa_onnx.__version__!="1.13.8":
        raise ValueError("Unverified V6")
    rec=sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(encoder),decoder=str(m/"r4-decoder.onnx"),joiner=str(joiner),
        tokens=str(m/"tokens.txt"),num_threads=1,decoding_method="modified_beam_search",max_active_paths=16)
    def decode(x,pad):
        yield_to_emulator()
        s=rec.create_stream()
        s.accept_waveform(16000,np.pad(x,(pad*16,0)))
        rec.decode_stream(s)
        return words(s.result.text)
    return decode


def kind(first,second):
    if first not in TARGETS: return "other"
    if first==second: return "same"
    if not second or len(second)>2: return "length"
    if (set(second)-set(first)) & (COMPETING|BLOCKED): return "rival"
    if second==first[:1]: return "missing"
    if len(second)==2 and first[0]==second[0] and second[1].startswith("nh"): return "noun"
    if len(second)==2 and first[1]==second[1] and second[0][0]!=first[0][0]: return "head"
    return "otherMismatch"


def stretched(x,percent):
    # Sample the complete input on a new grid. Keep both endpoints exactly.
    n=max(2,(len(x)*percent+50)//100)
    t=np.arange(n,dtype=np.float64)*(len(x)-1)/(n-1)
    return np.interp(t,np.arange(len(x)),x).astype("f")


def verify(first,second,x,decode,points):
    reason=kind(first,second)
    stat=Counter({reason:1})
    if points is None:
        return stat
    a,b=points
    stat["dual" if .8<=a<=1 and .8<=b<=1 else "main" if .8<=a<=1 else "low"]+=1
    if (reason not in ("missing","noun","head") or not stat["dual"] or len(x)>80000):
        return stat
    stat["eligible"]+=1
    phase=100 if len(x)<=32000 else 0
    for shift in (320,640):
        stat["calls"]+=1
        if decode(x,phase+shift)!=first: break
    else:
        stat["supported"]+=1
    for percent in (95,105):
        stat["stretchCalls"]+=1
        if decode(stretched(x,percent),phase)!=first: break
    else:
        stat["stretchSupported"]+=1
    return stat


def audit(lab):
    with (TOOLS.parent/"emulator/M1-reference-r.csv").open(encoding="utf-8-sig") as f:
        refs={r["fixture"]:r for r in csv.DictReader(f)}
    root=lab/"research-joint/v6retry"
    decode,support=engine(lab),evidence(lab)
    for profile in ("BACKGROUND","PREFIX"):
        for name,info,cases in batches([root/f"cold-onnx-{profile}"]):
            ref=refs.pop(name)
            path=fixture(lab,name)
            if (info["apk"].lower()!=APK or info["model"]!="vi-r4-opt" or
                    info["profile"]!=profile or sha(path)!=info["inputSha"].lower()):
                raise ValueError("Unverified inputs")
            warned={s["group"] for s in score(ref,info,cases) if s["status"]=="WARN"}
            summary={}
            with zipfile.ZipFile(path) as z:
                for i,row in enumerate(cases):
                    group=GROUPS[ref["groups"][i]]
                    new=row["outcome"]=="CONFIRM" and ref["outcomes"][i]!="C"
                    alert=new and group in warned
                    if not alert and row["disagree"]!="true": continue
                    key=(group,int(alert),row["outcome"])
                    total=summary.setdefault(key,Counter())
                    total["n"]+=1
                    if profile=="PREFIX":
                        total["wake"]+=1
                        continue
                    if row["acousticVeto"]=="true":
                        total["acousticVeto"]+=1
                        continue
                    total["disagree"]+=1
                    head=row["differentHead"]=="true"
                    tail=row["differentTail"]=="true"
                    total["both" if head and tail else "headOnly" if head else "tailOnly" if tail else "neither"]+=1
                    x=np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype("f")/32768
                    lead=x[:len(x)-int(row["skippedSamples"])]
                    first=decode(lead,100 if len(lead)<=32000 else 0)
                    second=decode(x,200)
                    points=support(x,TARGETS.index(first),row["elevatedFloor"]=="true") if first in TARGETS else None
                    stats=verify(first,second,x,decode,points)
                    # Reference transcript is read after inference, for scoring only.
                    target=words(z.read(f"{i}.ref").decode("utf-8-sig"))
                    if stats["supported"] or stats["stretchSupported"]:
                        stats["wrong"]+=int(first!=target or group not in ("play","stop"))
                    total.update(stats)
            for (group,alert,outcome),stats in sorted(summary.items()):
                yield dict(fixture=name,group=group,warn=alert,outcome=outcome,**{k:stats[k] for k in (
                    "n wake acousticVeto disagree headOnly tailOnly both neither same length rival other otherMismatch "
                    "missing noun head dual main low eligible calls supported stretchCalls stretchSupported wrong").split()})
    if refs: raise ValueError("Incomplete reference")


if __name__=="__main__":
    rows=list(audit(Path(sys.argv[1]).resolve()))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["wrong"] for r in rows):
        sys.exit("Unsafe proposal")
