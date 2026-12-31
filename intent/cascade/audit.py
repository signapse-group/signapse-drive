"""Audit paired runs and write comparable metrics. Python standard library only."""
import csv
import hashlib
import statistics as stats
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent
v3 = root.parent / "v3"
modes = ["hybrid", "cascade"]
negative = {"BLOCK", "OUT_OF_SCOPE", "NEGATE", "CANCEL"}


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(name, rows, fields=None):
    with (root/name).open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields or rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


for entry in read(v3/"manifest.csv"):
    if entry["file"].startswith("models/"):
        assert hashlib.sha256((v3/entry["file"]).read_bytes()).hexdigest() == entry["sha256"]

ref = [r for r in read(v3/"android.csv") if r["method"] == "hybrid"]
data = {m: read(root/(m+".csv")) for m in modes}
assert len(ref) == len(data["hybrid"]) == len(data["cascade"]) == 845
changes = []
for old, h, c in zip(ref, data["hybrid"], data["cascade"]):
    assert all(old[k] == h[k] for k in h if k != "route"), h
    assert all(h[k] == c[k] for k in ("split","text","expected","slot"))
    if any(c[k] != h[k] for k in ("prediction","decision","parameter")):
        changes.append(dict(c, hybrid_pred=h["prediction"], hybrid_kept=h["decision"],
                            hybrid_slot=h["parameter"]))

write("changes.csv", changes, [*data["cascade"][0], "hybrid_pred", "hybrid_kept", "hybrid_slot"])
print("Changed", len(changes))
groups = dict(combined=["test","fresh","holdout","confirm"],
              safety=["risk","stress","safety"], all_negative=["test","fresh","holdout","confirm","risk","stress","safety"])
for key in ["test","fresh","holdout","confirm","dev"]:
    groups[key] = [key]
metrics = []
for mode, rows in data.items():
    for group, splits in groups.items():
        batch = [r for r in rows if r["split"] in splits]
        if group == "all_negative":
            batch = [r for r in batch if r["expected"] in negative]
        pos = [r for r in batch if r["expected"] not in negative]
        kept = [r for r in batch if r["decision"] != "-"]
        slots = [r for r in pos if r["slot"] != "-"]
        routes = Counter(r["route"] for r in batch)
        correct = sum(r["prediction"] == r["expected"] for r in batch)
        rec = dict(mode=mode, split=group, n=len(batch),
                   correct=correct if group not in ("all_negative","safety") else "-",
                   positive=len(pos), kept=len(kept),
                   right=sum(r["decision"] == r["expected"] for r in kept),
                   deferred=sum(r["decision"] == "-" for r in pos),
                   false_actions=sum(r["expected"] in negative for r in kept),
                   slots=len(slots), slot_ok=sum(r["decision"] == r["expected"] and r["parameter"] == r["slot"] for r in slots),
                   direct=routes["direct"], fast=routes["fast"], both=routes["both"])
        metrics.append(rec)
        if group in ("combined","all_negative","confirm","dev"):
            print(*rec.values())
write("metrics.csv", metrics)
runs = read(root/"runs.csv")
assert len(runs)==12 and all(r["n"]=="6144" for r in runs)
for r in runs:
    for k in ("loaded","settled"):
        r[k+"_delta_kib"] = int(r[k+"_kib"])-int(r["base_kib"])
summary = []
for name in list(runs[0])[3:]:
    pairs = [[float(r[name]) for r in runs if r["mode"]==m] for m in modes]
    assert all(len(a)==6 for a in pairs)
    h,c = map(stats.median,pairs)
    summary.append(dict(metric=name,hybrid=round(h,3),cascade=round(c,3),
                        change_pct=round(100*(c/h-1),2) if h else "-",
                        cascade_lower=sum(b<a for a,b in zip(*pairs))))
write("summary.csv", summary)
