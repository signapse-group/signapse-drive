"""PC shadow test. No Android integration and no decision based on score alone."""
from v5 import yield_to_emulator
from v4 import inputs, TARGET
from adapt import session, fbank, sha, REPO
from screen_v5 import batch, support_fn, verify_inputs, DEV, HELD
from pathlib import Path
from contextlib import redirect_stdout
import argparse
import csv
import sys
import numpy as np


def feature(h):
    # All frames use the initial decoder state only. No reference history.
    if len(h) < 2 or not np.isfinite(h).all():
        raise ValueError("Bad encoder output")
    a, b = np.array_split(h, 2)
    return np.concatenate((a.mean(0), b.mean(0), h.max(0), h.min(0), h.std(0))).astype(float)


def category(ids):
    return {(TARGET[0],TARGET[1]):0, (TARGET[2],TARGET[1]):1}.get(tuple(ids),2)


def softmax(z):
    e = np.exp(z-z.max(axis=-1,keepdims=True))
    return e/e.sum(axis=-1,keepdims=True)


def train(rows):
    x = np.stack([feature(r["h"][:,0]) for r in rows])
    y = np.array([category(r["target"]) for r in rows])
    if list(np.bincount(y)) != [62,55,393]:
        raise ValueError("Unexpected classes")
    mu, std = x.mean(0), np.maximum(x.std(0),.02)
    x = np.column_stack(((x-mu)/std, np.ones(len(x))))
    w = np.zeros((x.shape[1],3))
    target = np.eye(3)[y]
    # Fixed hyperparameters. No selection on development or regression.
    for step in range(160):
        if step%10 == 0:
            yield_to_emulator()
        w -= .01*(x.T@(softmax(x@w)-target)/len(x) + .05*w)
    return tuple(t.astype("<f4") for t in (mu,std,w))


def report(name, seq, params):
    mu, std, w = params
    stats = {}
    for features, label, old in seq:
        p = softmax(np.append((features-mu)/std,1)@w)
        row = stats.setdefault(label,dict.fromkeys(
            "cases correct80 wrong80 correct995 wrong995 oldCorrect oldWrong extraCorrect extraWrong".split(),0))
        row["cases"] += 1
        for j in (0,1):
            same = label==j
            for limit, key in ((.8,"80"),(.995,"995")):
                row[("correct" if same else "wrong")+key] += int(p[j] >= limit)
            if old is not None:
                row["oldCorrect" if same else "oldWrong"] += int(old[j]>=.8)
                row["extraCorrect" if same else "extraWrong"] += int(.2 <= old[j] < .8 and p[j]>=.995)
    for label, row in sorted(stats.items()):
        if name=="validation":
            for k in ("oldCorrect","oldWrong","extraCorrect","extraWrong"):
                row[k]=""
        yield dict(batch=name,group=("play","stop","other")[label],**row)


def study(lab, held, risk=False):
    yield_to_emulator()
    with redirect_stdout(sys.stderr):
        _, model, _, _, _, _, fit, dev, neg = inputs(lab)
    params = train(fit+neg)
    folder = (lab/"research-r4-v5").resolve()
    if folder.parent != lab:
        raise ValueError("Use a private Lab")
    path = folder/"encoder-guard.f32"
    data = b"".join(t.tobytes() for t in params)
    if not path.exists():
        with path.open("xb") as out:
            out.write(data)
    if path.read_bytes()!=data:
        raise ValueError("Changed shadow weights")
    print(sha(path),file=sys.stderr)
    if not held and not risk:
        yield from report("validation", ((feature(r["h"][:,0]),category(r["target"]),None) for r in dev),params)
    del fit, dev, neg
    groups = HELD if held else DEV
    if risk:
        groups = [f"vkyc/{name}" for name in ("music10","music0","track1-10db","track1-0db","track2-10db","track2-0db")]
        verify_inputs(lab,groups)
        with (REPO/"emulator/M1-r4-v3-room.csv").open(encoding="utf-8-sig") as f:
            room = [r for r in csv.DictReader(f) if r["condition"]=="original"]
        if len(room)!=8 or sum(int(r["cases"]) for r in room)!=712:
            raise ValueError("Incomplete room reference")
        for r in room:
            name = r["batch"].split("-vi-")[0].replace("room-","room/")
            if sha(lab/(name+".zip"))!=r["inputSha"].lower():
                raise ValueError("Unexpected room audio")
            groups.append(name)
    else:
        verify_inputs(lab,groups)
    support = support_fn(lab)
    enc = session(model/"r4-encoder.onnx")
    dec = session(model/"r4-decoder.onnx").run(None,{"y":np.array([[-1,0]],dtype=np.int64)})[0]
    def stream(key):
        for words, raw in batch(lab,key):
            yield_to_emulator()
            x = fbank(np.pad(raw,(1600 if len(raw)<=32000 else 0,0)))
            y, size = enc.run(None,{"x":x[None],"x_lens":np.array([len(x)],np.int64)})
            z = feature(np.tanh(y[0,:int(size[0])]+dec))
            yield z, {"mở nhạc":0,"tắt nhạc":1}.get(" ".join(words),2), support(raw)
    for key in groups:
        yield from report(key,stream(key),params)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--held",action="store_true")
    mode.add_argument("--risk",action="store_true")
    args = cli.parse_args()
    writer = None
    bad = 0
    for r in study(args.lab.resolve(), args.held, args.risk):
        if writer is None:
            writer = csv.DictWriter(sys.stdout,r,lineterminator="\n")
            writer.writeheader()
        writer.writerow(r)
        bad += r["wrong995"]
    if bad:
        sys.exit("Unsafe acoustic support at 0.995, research only")
