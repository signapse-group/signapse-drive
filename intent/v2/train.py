# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["fasttext-wheel==0.9.2","numpy==1.26.4","scikit-learn==1.9.1","scipy==1.17.1"]
# ///
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
import hashlib
import json
import random
import time
import tempfile
from data import build, HERE, write, norm, SAFE
from predict import IntentVI
import fasttext
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.metrics import f1_score

rows=build()
train=[(x,y) for s,y,_,x,_ in rows if s=="train"]
random.Random(42).shuffle(train)
texts,labels=zip(*train)
dev,truth=zip(*[(x,y) for s,y,_,x,_ in rows if s=="dev"])
folder=HERE/"models"
folder.mkdir(exist_ok=True)
v=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,lowercase=False,token_pattern=r"(?u)\b\w+\b")
X=v.fit_transform(texts)
validation=[["model","parameter","correct","total"]]
best=-1
for c in (.25,1,4):
    m=LinearSVC(C=c,dual=True,random_state=42,max_iter=5000).fit(X,labels)
    score=sum(m.predict(v.transform(dev))==np.array(truth))
    validation.append(["svm",c,score,len(dev)])
    if score>best:
        best=score
        svm=m
meta=dict(name="Signapse Drive Intent VI",version=2,labels=svm.classes_.tolist(),
          features=v.get_feature_names_out().tolist(),C=svm.C)
# Minimum gap for accepting an action. Select only on dev.
d=svm.decision_function(v.transform(dev))
gap=np.sort(d)[:,-1]-np.sort(d)[:,-2]
p=svm.classes_[d.argmax(axis=1)]
candidates=[]
for t in [.05,.1,.15,.2,.25,.3,.4,.5,.6,.7]:
    a=[i for i,y in enumerate(p) if y not in SAFE and gap[i]>=t]
    correct=sum(p[i]==truth[i] for i in a)
    candidates.append((correct-5*(len(a)-correct),t))
    validation.append(["gap",t,correct,len(a)])
meta["threshold"]=max(candidates)[1]
(folder/"svm.json").write_bytes(json.dumps(meta,ensure_ascii=False).encode())
with (folder/"svm.f32").open("wb") as f:
    for a in (v.idf_,svm.intercept_,svm.coef_):
        f.write(a.astype("<f4").tobytes())
runtime=IntentVI(folder)
all_x=[r[3] for r in rows]
assert np.all(svm.predict(v.transform(all_x))==[runtime.predict(x) for x in all_x])
with tempfile.TemporaryDirectory() as tmp:
    path=os.path.join(tmp,"train.txt")
    with open(path,"w",encoding="utf8") as f:
        for x,y in train:
            f.write(f"__label__{y} {x}\n")
    best=-1
    for epoch in (10,30,60):
        model=fasttext.train_supervised(path,dim=32,wordNgrams=2,bucket=20000,
            epoch=epoch,lr=.5,thread=1,verbose=0)
        score=sum(model.predict(x)[0][0][9:]==y for x,y in zip(dev,truth))
        validation.append(["ft",epoch,score,len(dev)])
        if score>best:
            best=score
            model.save_model(str(folder/"fasttext.bin"))
write("validation.csv",validation)
summary=[["model","split","correct","total","macro_f1","false_actions","negatives","p50_us","p95_us"]]
preds=[["model","split","text","expected","predicted"]]
checks={}
for version,path in [("v1",HERE.parent/"models"),("v2",folder)]:
    ft=fasttext.load_model(str(path/"fasttext.bin"))
    for method,fn in [("SVM",IntentVI(path).predict),("fastText",lambda x:ft.predict(norm(x))[0][0][9:])]:
        for split in ("test","fresh","stress","risk"):
            sub=[r for r in rows if r[0]==split]
            xs=[r[3] for r in sub]
            expected=[r[1] for r in sub]
            actual=[fn(x) for x in xs]
            for x,y,b in zip(xs,expected,actual):
                preds.append([version+method,split,x,y,b])
                if method=="SVM":
                    checks.setdefault(x,[]).append(b)
            times=[]
            for _ in range(10):
                for x in xs:
                    start=time.perf_counter_ns()
                    fn(x)
                    times.append((time.perf_counter_ns()-start)/1000)
            neg=[b for y,b in zip(expected,actual) if y in SAFE]
            summary.append([version+method,split,sum(a==b for a,b in zip(expected,actual)),len(xs),
                round(f1_score(expected,actual,average="macro",labels=sorted(set(expected)),zero_division=0),4),
                sum(b not in SAFE for b in neg),len(neg),*np.round(np.percentile(times,[50,95]),2)])
write("summary.csv",summary)
write("predictions.csv",preds)
write("cases.csv",[[s,y,x,z or "-",*checks[x]] for s,y,g,x,z in rows if x in checks])
write("manifest.csv",[["file","bytes","sha256"]]+[[p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest()]
    for p in [HERE/"dataset.csv",folder/"svm.json",folder/"svm.f32",folder/"fasttext.bin"]])
print(summary)
