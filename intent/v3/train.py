# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["fasttext-wheel==0.9.2","numpy==1.26.4","scikit-learn==1.9.1","scipy==1.17.1"]
# ///
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import csv
import json
import random
import tempfile
import sys
from pathlib import Path
import fasttext
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

root = Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
from dataset import norm, VALUES
from predict import IntentVI

def read(name):
    with name.open(encoding="utf8") as f:
        return list(csv.DictReader(f))

def write(name, rows):
    with (root/name).open("w",newline="",encoding="utf8") as f:
        csv.writer(f,lineterminator="\n").writerows(rows)

def augment(old):
    rng=random.Random(334)
    vals={k:v.split("|")[0].split(",") for k,v in VALUES.items()}
    vals["num"] += ["hai mươi lăm","năm mươi","ba mươi","tám mươi","sáu mươi lăm","75","85"]
    vals["app"] += ["google maps","spotify","youtube","bản đồ","viber","play store"]
    vals["place"] += ["bến xe miền đông","nhà ga","nha trang","nhà hát lớn","hồ gươm"]
    seen={r["text"] for r in old}
    train=[(r["text"],r["intent"]) for r in old if r["split"]=="train"]
    for row in (root/"more.txt").read_text(encoding="utf8").splitlines():
        label,*patterns=row.split("|")
        assert label in {y for x,y in train}
        for template in patterns:
            for j in range(32):
                x=template.format(**{k:rng.choice(v) for k,v in vals.items()})
                if j:
                    pre=rng.choice(["","anh muốn","em ơi","giúp mình","này bạn","cho tôi","bạn","anh nhờ","giờ",""])
                    post=rng.choice(["","một tí","đi nào","giùm","nhé","giúp mình nhé","đi","với","hộ tôi","nha"])
                    if label in ["NEGATE","CANCEL","OUT_OF_SCOPE"] or "quá" in x:
                        pre=rng.choice(["","ừ","nè","này","bạn ơi","ơ","trợ lý"])
                        post=rng.choice(["","đấy","nha","nhé","mà","đó"])
                    x=f"{pre} {x} {post}"
                x=norm(x)
                if x not in seen:
                    seen.add(x)
                    train.append((x,label))
    rng.shuffle(train)
    write("train.csv",[["text","intent"]]+train)
    return train

def main():
    data=read(root.parent/"v2/dataset.csv")
    train=augment(data)
    dev,truth=zip(*[(r["text"],r["intent"]) for r in data if r["split"]=="dev"])
    folder=root/"models"
    folder.mkdir(exist_ok=True)
    xs,ys=zip(*train)
    vec=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,lowercase=False,token_pattern=r"(?u)\b\w+\b")
    X=vec.fit_transform(xs)
    print(X.shape,flush=True)
    scores=[["model","config","correct","total"]]
    best=-1
    for c in (.25,1,4):
        m=LinearSVC(C=c,dual=True,random_state=42,max_iter=5000).fit(X,ys)
        hits=sum(m.predict(vec.transform(dev))==np.array(truth))
        scores.append(["SVM",c,hits,len(dev)])
        if hits>best:
            best,svm=hits,m
    meta=dict(name="Signapse Drive Intent VI",version=3,labels=svm.classes_.tolist(),
        features=vec.get_feature_names_out().tolist(),C=svm.C,threshold=.4)
    (folder/"svm.json").write_bytes(json.dumps(meta,ensure_ascii=False).encode())
    with (folder/"svm.f32").open("wb") as f:
        for a in (vec.idf_,svm.intercept_,svm.coef_):
            f.write(a.astype("<f4").tobytes())
    rt=IntentVI(folder)
    assert np.all(svm.predict(X)==[rt.predict(x) for x in xs])
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"train.txt"
        path.write_text("".join(f"__label__{b} {a}\n" for a,b in train),encoding="utf8")
        best=-1
        for epoch in (10,30,60):
            ft=fasttext.train_supervised(str(path),dim=32,wordNgrams=2,bucket=20000,
                epoch=epoch,lr=.5,thread=1,verbose=0)
            hits=sum(ft.predict(x)[0][0][9:]==y for x,y in zip(dev,truth))
            scores.append(["fastText",epoch,hits,len(dev)])
            if hits>best:
                best=hits
                ft.save_model(str(folder/"fasttext.bin"))
    write("validation.csv",scores)
    print(scores)

if __name__=="__main__":
    main()
