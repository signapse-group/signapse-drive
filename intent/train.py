# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["fasttext-wheel==0.9.2", "numpy==1.26.4", "scikit-learn==1.9.1", "scipy==1.17.1"]
# ///
"""Run with uv run intent/train.py. PC text benchmark only."""
import csv
import hashlib
import json
import os
import random
import time
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import fasttext
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.svm import LinearSVC
from dataset import ROOT, SAFE, generate, norm

OUT = ROOT / "models"


def save_csv(name, rows):
    with (ROOT / name).open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    rows = generate()
    OUT.mkdir(exist_ok=True)
    splits = {part: [(x, y) for s, y, _, x in rows if s == part]
              for part in ("train", "dev", "test", "stress")}
    train = splits["train"]
    random.Random(42).shuffle(train)
    x, y = zip(*train)
    dev, truth = zip(*splits["dev"])
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, lowercase=False,
                          token_pattern=r"(?u)\b\w+\b", max_features=12000)
    features = vec.fit_transform(x)
    validation = []
    scores = []
    candidates = []
    for c in (0.25, 1, 4):
        clf = LinearSVC(C=c, random_state=42, dual=True, max_iter=5000).fit(features, y)
        score = accuracy_score(truth, clf.predict(vec.transform(dev)))
        validation.append(dict(model="SVM", config=f"C={c}", dev_accuracy=score))
        scores.append(score)
        candidates.append(clf)
    svm = candidates[np.argmax(scores)]
    # Compact, non-executable export. Reference predictor verifies every row.
    meta = dict(name="Signapse Drive Intent VI", version=1, labels=svm.classes_.tolist(),
                features=vec.get_feature_names_out().tolist(), C=svm.C,
                dtype="little-endian float32", order=["idf", "intercept", "weights by class"])
    (OUT / "svm.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf8")
    with (OUT / "svm.f32").open("wb") as f:
        for a in (vec.idf_, svm.intercept_, svm.coef_):
            f.write(a.astype("<f4").tobytes())
    from predict import IntentVI
    runtime = IntentVI()
    all_x = [r[-1] for r in rows]
    assert [runtime.predict(t) for t in all_x] == svm.predict(vec.transform(all_x)).tolist()
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "train.txt"
        source.write_text("".join(f"__label__{b} {a}\n" for a,b in train), encoding="utf8")
        best = -1
        for epoch in (10, 30, 60):
            model = fasttext.train_supervised(str(source), dim=32, wordNgrams=2, bucket=20000,
                                               epoch=epoch, lr=.5, thread=1, verbose=0)
            score = accuracy_score(truth, [model.predict(t)[0][0][9:] for t in dev])
            validation.append(dict(model="fastText", config=f"epoch={epoch}", dev_accuracy=score))
            if score > best:
                best = score
                model.save_model(str(OUT / "fasttext.bin"))
    ft = fasttext.load_model(str(OUT / "fasttext.bin"))
    save_csv("validation.csv", validation)
    predictions, summary, by_intent = [], [], []
    for name, predict in [("SVM", runtime.predict), ("fastText", lambda t: ft.predict(norm(t))[0][0][9:])]:
        for split in ("test", "stress"):
            texts, expected = zip(*splits[split])
            actual = [predict(t) for t in texts]
            for t, a, b in zip(texts, expected, actual):
                predictions.append(dict(model=name, split=split, text=t, expected=a, predicted=b))
            if split == "test":
                for label in sorted(set(expected)):
                    hits = [b == a for a,b in zip(expected,actual) if a == label]
                    by_intent.append(dict(model=name, intent=label, correct=sum(hits), total=len(hits)))
            neg = [b for a,b in zip(expected,actual) if a in SAFE]
            times = []
            for _ in range(10):
                for t in texts:
                    start = time.perf_counter_ns()
                    predict(t)
                    times.append((time.perf_counter_ns()-start)/1000)
            rec = dict(model=name, split=split, correct=sum(a==b for a,b in zip(expected,actual)),
                       total=len(texts), macro_f1=round(f1_score(expected,actual,average="macro",
                       labels=sorted(set(expected)),zero_division=0),4), non_action=len(neg),
                       false_actions=sum(b not in SAFE for b in neg),
                       p50_us=round(np.median(times),2),p95_us=round(np.percentile(times,95),2))
            print(rec)
            summary.append(rec)
    save_csv("predictions.csv", predictions)
    save_csv("by_intent.csv", by_intent)
    save_csv("summary.csv", summary)
    save_csv("artifacts.csv", [dict(file=p.name, bytes=p.stat().st_size,
        sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in
        [ROOT/"dataset.csv",OUT/"svm.json",OUT/"svm.f32",OUT/"fasttext.bin"]])


if __name__ == "__main__":
    main()
