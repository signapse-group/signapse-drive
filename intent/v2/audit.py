"""Validate PC and Android results and count deferred commands separately."""
from collections import Counter
import csv
import hashlib
from data import HERE, SAFE, write


def load(path):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


for root,manifest in [(HERE.parent,"artifacts.csv"),(HERE,"manifest.csv")]:
    for entry in load(root/manifest):
        file = entry["file"]
        path = (root if file=="dataset.csv" else root/"models") / file
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry["sha256"],file
dataset=load(HERE/"dataset.csv")
assert len({r["text"] for r in dataset})==len(dataset)
assert Counter(Counter(r["intent"] for r in dataset if r["split"]=="train").values())=={400:32}
rows=load(HERE/"android.csv")
pc=load(HERE/"predictions.csv")
for version in ["1","2"]:
    expected={r["text"]:r["predicted"] for r in pc if r["model"]=="v"+version+"SVM"}
    assert len(expected)==509
    assert expected=={r["text"]:r["raw"] for r in rows if r["version"]==version}
records=[["split","actions","right_label","wrong_label","deferred","negative","false_action",
          "slot_total","correct_label_and_slot","accepted_label_and_slot"]]
for split in ["test","fresh","stress","risk"]:
    sub=[r for r in rows if r["split"]==split and r["version"]=="2"]
    pos=[r for r in sub if r["expected"] not in SAFE]
    neg=[r for r in sub if r["expected"] in SAFE]
    slots=[r for r in pos if r["expected_slot"]!="-"]
    record=[split,len(pos),sum(r["decision"]==r["expected"] for r in pos),
            sum(r["decision"] not in ("-",r["expected"]) for r in pos),
            sum(r["decision"]=="-" for r in pos),len(neg),sum(r["decision"]!="-" for r in neg),
            len(slots),sum(r["raw"]==r["expected"] and r["slot"]==r["expected_slot"] for r in slots),
            sum(r["decision"]==r["expected"] and r["slot"]==r["expected_slot"] for r in slots)]
    print(record)
    records.append(record)
write("policy.csv",records)

labels=sorted({r["intent"] for r in dataset})
models=sorted({r["model"] for r in pc})
table=[["split","label","total"]+models]
for split in ("test","fresh"):
    for label in labels:
        counts=[]
        for model in models:
            cases=[r for r in pc if r["model"]==model and r["split"]==split and r["expected"]==label]
            assert len(cases)==(6 if split=="test" else 3)
            counts.append(sum(r["predicted"]==label for r in cases))
        table.append([split,label,len(cases)]+counts)
write("by-intent.csv",table)

