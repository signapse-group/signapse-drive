# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["fasttext-wheel==0.9.2","numpy==1.26.4"]
# ///
"""Export plain matrices for the supervised softmax word-bigram models only."""
import csv
import json
import sys
import hashlib
from pathlib import Path
import fasttext

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
from predict import IntentVI
from dataset import norm

def read(path):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))

def export():
    old=root.parent/"v2"
    for item in read(old/"manifest.csv"):
        f=item["file"]
        assert hashlib.sha256(((old if f=="dataset.csv" else old/"models")/f).read_bytes()).hexdigest()==item["sha256"]
    rows=[[r["split"],r["intent"],r["text"],r["slot"] or "-"]
          for r in read(old/"dataset.csv") if r["split"]!="train"]
    seen={r["text"] for r in read(root/"train.csv")}
    assert not seen.intersection(r[2] for r in rows)
    seen.update(r[2] for r in rows)
    for split in ("holdout","confirm"):
        for line in (root/(split+".txt")).read_text(encoding="utf8").splitlines():
            y,*tests=line.split("|")
            for item in tests:
                t,_,slot=item.partition("=")
                x=norm(t)
                assert x not in seen,x
                seen.add(x)
                rows.append([split if y!="BLOCK" else "safety",y,x,slot or "-"])
    for path in (old,root):
        folder=path/"models"
        m=fasttext.load_model(str(folder/"fasttext.bin"))
        svm=IntentVI(folder)
        args=m.f.getArgs()
        assert args.wordNgrams==2 and args.maxn==0 and args.dim==32 and args.bucket==20000
        out=folder if path==root else root/"export"/path.name
        out.mkdir(parents=True,exist_ok=True)
        metadata=dict(words=m.get_words(),labels=[s[9:] for s in m.get_labels()],dim=args.dim,bucket=args.bucket)
        (out/"ft.json").write_bytes(json.dumps(metadata,ensure_ascii=False).encode())
        with (out/"ft.f32").open("wb") as f:
            f.write(m.get_input_matrix().astype("<f4").tobytes())
            f.write(m.get_output_matrix().astype("<f4").tobytes())
        for r in rows:
            label,p=m.predict(r[2],k=2)
            r.extend([svm.predict(r[2]),label[0][9:],float(p[0]-p[1])])
    with (root/"cases.csv").open("w",encoding="utf8",newline="") as f:
        csv.writer(f,lineterminator="\n").writerows(rows)
if __name__=="__main__":
    export()
