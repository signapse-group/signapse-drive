"""Shadow alternate verification before music gate. Preserve original hard veto."""
from phase_guard import (params,np,words,TARGETS,csv,zipfile,Path,sys,batches,fixture,sha,
                         classify,features,scores,APK,Counter,argparse,relative_floor,recordings,
                         variants,simulated,instrumental,HOLD,yield_to_emulator)
from disputes_v6 import engine,stretched

COLUMNS=("cases baseRight weakRight peerRight peerWrong stableRight stableWrong "
         "doubleRight doubleWrong supportedRight supportedWrong calls").split()


def probe(x,models,decode):
    x=np.asarray(x,dtype="f")
    if not 320<=len(x)<=80000: return [],0
    base,peer,_=classify(models,x)
    flags={"base":set(np.where(base>=.8)[0]),"weak":set(np.where((base>=.2)&(base<.8))[0])}
    candidates=flags["weak"] & set(np.where(peer>=.8)[0])
    flags["peer"]=candidates
    if not candidates: return flags,0
    label,=candidates
    expected=TARGETS[label]
    a,b=(stretched(x,rate) for rate in (95,105))
    peer_model=models[int(relative_floor(x.astype(float))<.2)]
    checks=scores(np.stack([features(a),features(b)]),peer_model)[:,label]
    if not np.all((.8<=checks)&(checks<=1.)): return flags,0
    flags["stable"]={label}
    pad=100 if len(x)<=32000 else 0
    for j,(signal,lead) in enumerate(((x,pad),(x,200),(a,pad),(b,pad)),1):
        if decode(signal,lead)!=expected: return flags,j
        if j==2: flags["double"]={label}
    flags["supported"]={label}
    return flags,4


def summarize(row,result,y):
    flags,calls=result
    row["cases"]+=1
    row["calls"]+=calls
    if not flags: return
    for stage,idx in flags.items():
        row[stage+"Right"]+=int(y in idx)
        row[stage+"Wrong"]+=int(bool(idx-{y}))


def source(lab,held=False):
    path,=lab.glob("music-24s-*.wav")
    if sha(path)!=HOLD: raise ValueError("Unexpected music bed")
    bed=instrumental(path)
    rng=np.random.default_rng(81927)
    for split,_,_,target,signal in recordings(lab):
        yield_to_emulator()
        if split!=("test" if held else "validation"): continue
        for mode,x in variants(signal,bed,rng):
            yield "vkyc-"+mode,("play","stop","device")[target],target,x
    if not held:
        for name,target,signal in simulated(lab):
            for mode,x in variants(signal,bed,rng):
                yield "piper-"+mode,name,target,x


def run(lab,mode):
    models=params(lab)
    decode=engine(lab)
    def emit(name,stats):
        for group,row in sorted(stats.items()):
            yield dict(fixture=name,group=group,**{k:row[k] for k in COLUMNS})
    if mode in ("dev","held"):
        stats={}
        for name,group,y,x in source(lab,mode=="held"):
            yield_to_emulator()
            row=stats.setdefault(name,{}).setdefault(group,Counter())
            result=probe(x,models,decode)
            summarize(row,result,y)
        for name,groups in sorted(stats.items()):
            yield from emit(name,groups)
        return
    root=lab/"research-joint/v7trim"
    for series in ("BACKGROUND","room"):
        for name,info,cases in batches([root/f"cold-onnx-{series}"]):
            path=fixture(lab,name)
            if (info["apk"].lower()!=APK or info["model"]!="vi-r4-opt" or
                info["profile"]!="BACKGROUND" or sha(path)!=info["inputSha"].lower()):
                raise ValueError("Changed V7 fixture")
            stats={}
            with zipfile.ZipFile(path) as z:
                for i,r in enumerate(cases):
                    yield_to_emulator()
                    if mode=="audit" and not (r["state"]=="READY" and r["outcome"]=="CONFIRM" and
                            r["acousticVeto"]=="true" and r["disagree"]=="false" and
                            r["veto"]=="false" and r["retries"]=="1"):
                        continue
                    if mode=="risk" and name not in ("vkyc-dev","challenge","challenge-noise",
                            "negative","negative-noise","pairs","pairs-noise") and series!="room":
                        continue
                    x=np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype("f")/32768
                    result=probe(x,models,decode)
                    ref=words(z.read(f"{i}.ref").decode("utf-8-sig"))
                    label=TARGETS.index(ref) if ref in TARGETS and series!="room" else 2
                    group=("play","stop","negative")[label]
                    summarize(stats.setdefault(group,Counter()),result,label)
            yield from emit(name,stats)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    cli.add_argument("mode",choices=["dev","held","risk","audit"])
    args=cli.parse_args()
    rows=list(run(args.lab.resolve(),args.mode))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["supportedWrong"] for r in rows): sys.exit("Unsafe support")
