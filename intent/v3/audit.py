"""Compute paired metrics, keeping model accuracy separate from candidate precision."""
import csv
from collections import Counter
import hashlib
from pathlib import Path

root=Path(__file__).resolve().parent
safe={"NEGATE","CANCEL","OUT_OF_SCOPE","BLOCK"}

def read(p):
    with (root/p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def write(p,rows):
    with (root/p).open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

rows=read("android.csv")
methods=sorted({r["method"] for r in rows})
current = {"v2SVM", "v2FT", "v3SVM", "v3FT", "mix", "route", "agree", "hybrid"}
assert set(methods) in (current, current | {"rulesFT", "rulesMix", "rulesSVM"})
train=read("train.csv")
seen=set(r["text"] for r in train)
assert len(seen)==len(train) and not seen.intersection(r["text"] for r in rows)
with (root/"cases.csv").open(encoding="utf8") as f:
    cases=list(csv.reader(f))
assert len(cases)==845
for method in methods:
    sub=[r for r in rows if r["method"]==method]
    assert len(sub)==len(cases)
    for r,c in zip(sub,cases):
        assert [r[k] for k in ("split","expected","text","slot")]==c[:4]
        k={"v2SVM":4,"v2FT":5,"v3SVM":7,"v3FT":8}.get(method)
        if k:
            assert r["prediction"]==c[k]
            if method.endswith("FT"):
                assert abs(float(r["gap"])-float(c[k+1]))<1e-4
    assert set(Counter(r["expected"] for r in sub if r["split"]=="holdout").values())=={4}

def pct(n,d):
    return round(100*n/d,2) if d else "-"

def stats(method,split,subset):
    sub=[r for r in rows if r["method"]==method and r["split"] in subset]
    neg=[r for r in sub if r["expected"] in safe]
    pos=[r for r in sub if r["expected"] not in safe]
    slots=[r for r in pos if r["slot"]!="-"]
    kept=[r for r in sub if r["decision"]!="-"]
    correct=sum(r["expected"]==r["prediction"] for r in sub)
    right=sum(r["expected"]==r["decision"] for r in kept)
    return dict(method=method,split=split,n=len(sub),correct=correct if split!="safety" else "-",
        accuracy=pct(correct,len(sub)) if split!="safety" else "-",positives=len(pos),kept=len(kept),
        correct_kept=right,precision=pct(right,len(kept)),recall=pct(right,len(pos)),
        held=sum(r["decision"]=="-" for r in pos),negatives=len(neg),
        unsafe=sum(r["decision"]!="-" for r in neg),slots=len(slots),
        slot_ok=sum(r["expected"]==r["decision"] and r["slot"]==r["parameter"] for r in slots))

groups={"all":["test","fresh","holdout"],"safety":["risk","stress","safety"]}
groups["combined"]=["test","fresh","holdout","confirm"]
for split in ("confirm","test","fresh","holdout","dev"):
    groups[split]=[split]
summary=[stats(m,g,s) for m in methods for g,s in groups.items()]
write("summary.csv",summary)
for r in summary:
    if r["split"] in ("combined","safety","confirm"):
        print(*(r[k] for k in ("method","split","correct","accuracy","kept","correct_kept","precision","unsafe","slot_ok","slots")))
write("errors.csv",[r for r in rows if r["split"] in groups["combined"] and (r["expected"]!=r["prediction"] or
    r["slot"]!="-" and r["slot"]!=r["parameter"])])
write("manifest.csv",[dict(file=p.relative_to(root).as_posix(),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    for p in [root/"train.csv",root/"holdout.txt",root/"confirm.txt",*sorted((root/"models").glob("*"))]])

