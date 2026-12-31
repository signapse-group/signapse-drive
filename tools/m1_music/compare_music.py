"""Compare raw acoustic support and an offline upper bound. Do not simulate accepted commands."""
import csv
import zipfile

import numpy as np

from study import acoustic, WORDS, PRIMARY, ALTERNATE, sha, scores, THRESHOLD, features, read_model
from regression import batches, condition, fixture

R = "cbd2c325d8f5d9f65720a1fc622c345c937bb37ca68609fc67354722d2e0fa70"


def relative_floor(x):
    if not 8000 <= len(x) <= 192000:
        return 0.
    power = np.mean(x[:len(x)//320*320].reshape(-1,320)**2,axis=1)
    return np.sort(power)[len(power)//4]/power.mean() if power.mean() else 0.


def label(text):
    normalized = text.decode("utf-8-sig").strip().lower()
    return WORDS.index(normalized) if normalized in WORDS else 2


def compare(root, model):
    first, second = root/"music-veto.f32", root/"music-veto-bed.f32"
    if (sha(first),sha(second)) != (PRIMARY,ALTERNATE):
        raise ValueError("R weights changed")
    a,b,new = map(read_model,(first,second,model))
    for group in ("matrix","fourth","room-pause","room-rivals","room-music"):
        folder = root/f"m15-r-{group}"
        for name, info, cases in batches([folder]):
            if (info["apk"].lower() != R or info["model"] != "vi-r4-opt" or
                    info["profile"] != "BACKGROUND" or info["route"] != "FILE"):
                raise ValueError("Wrong R configuration")
            path = fixture(root,name)
            if sha(path) != info["inputSha"].lower():
                raise ValueError("Input mismatch")
            x, y, f, alt = [], [], [], []
            with zipfile.ZipFile(path) as z:
                for i, row in enumerate(cases):
                    wav = np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype(float)/32768
                    f.append(relative_floor(wav))
                    if (f[-1]>=.2) != (row["elevatedFloor"]=="true"):
                        raise ValueError("Wrong signal or routing")
                    x.append(features(wav))
                    y.append(label(z.read(f"{i}.ref")))
                    alt.append(acoustic(wav) if np.max(np.abs(wav)) > 1e-5 else np.zeros(1200,"f"))
            xs = np.array(x)
            floor = np.array(f)[:,None]
            primary, alternate = scores(xs,a)[:,:2], scores(xs,b)[:,:2]
            baseline = np.where(floor>=.2,alternate,primary)
            proposed = scores(np.array(alt),new)[:,:2]
            asr_gate = np.array([r["acousticVeto"]=="true" for r in cases])
            # A proposed recovery may only be assessed on the original candidate,
            # never after cancellation, ASR disagreement or rejected intent evidence.
            eligible = asr_gate & np.array([r["state"]=="READY" and r["outcome"] in ("REJECT","CONFIRM")
                                           and r["disagree"]=="false" and r["veto"]=="false"
                                           for r in cases])
            exact = np.array([r["errors"]=="0" for r in cases])
            applied = (proposed>=THRESHOLD) & (floor>=.02) & (floor<.2)
            consensus = applied & (primary>=.2) & (primary<.8) & (alternate>=.8)
            for k, target in enumerate(("play","stop","other")):
                mask = np.array(y)==k
                if not mask.any():
                    continue
                missed = mask & eligible & exact
                improved = (missed & applied[:,k]) if k!=2 else np.zeros_like(mask)
                if k!=2 and np.any(missed & (baseline[:,k]>=.8)):
                    raise ValueError("PC baseline does not reproduce the acoustic veto")
                # For non-targets allow either wrong class. Exact acoustic proposals
                # are measured regardless of the original ASR decision for stress.
                bad = (slice(None) if k==2 else 1-k)
                def count_bad(flags):
                    return np.any(flags[:,bad].reshape(len(mask),-1), axis=1) & mask
                wrong_old, wrong_new = count_bad(baseline>=.8), count_bad(proposed>=.8)
                risky = count_bad(applied)
                risky_consensus = count_bad(consensus)
                yield dict(fixture=name, condition=condition(name), target=target,
                           cases=int(mask.sum()), actualCorrect=sum(row["correct"] for row,t in zip(cases,y) if t==k),
                           baselineSupport=int((baseline[mask,k]>=.8).sum()) if k!=2 else 0,
                           newSupport=int((proposed[mask,k]>=.8).sum()) if k!=2 else 0,
                           wrongOldSupport=int(wrong_old.sum()), wrongNewSupport=int(wrong_new.sum()),
                           exactBlocked=int(missed.sum()) if k!=2 else 0, shadowRecovery=int(improved.sum()),
                           shadowWrong=int(risky.sum()), shadowWrongAfterVeto=int((risky & asr_gate).sum()),
                           supportedRecovery=int((missed & consensus[:,k]).sum()) if k!=2 else 0,
                           supportedWrong=int(risky_consensus.sum()),
                           supportedWrongAfterVeto=int((risky_consensus & asr_gate).sum()),
                           inputSha=info["inputSha"], reportSha=info["reportSha"])


def run(root, candidate):
    rows = list(compare(root,candidate))
    with (candidate.parent/"report.csv").open("x",newline="") as f:
        w = csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("candidate",sha(candidate))
    print("fixtures",len(set(r["fixture"] for r in rows)))
    for key in ("cases","shadowWrong","shadowWrongAfterVeto","shadowRecovery","supportedRecovery",
                "supportedWrong","supportedWrongAfterVeto"):
        print(key,sum(r[key] for r in rows))
    if any(r["shadowWrong"] for r in rows):
        raise SystemExit("Rejected: competing evidence on non-targets")
