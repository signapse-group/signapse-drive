"""V6: match both alignments of a short request, leaving the full verifier unchanged."""
from v5 import inputs, arrays, TARGET, WEIGHT, check_export, sha, REPO, fit_rows, ridge, mean, yield_to_emulator
from adapt import session, corpus, fbank, validate_row
from screen_v5 import V5
from pathlib import Path
import argparse
import io
import csv
import hashlib
import numpy as np
import onnx
import sentencepiece


def aligned(lab, model, train, dev):
    # The second pass in Pipeline uses the complete WAV preceded by 200 ms.
    encoder, decoder, joiner = [session(model/f"r4-{k}.onnx") for k in ("encoder","decoder","joiner")]
    tok = sentencepiece.SentencePieceProcessor(model_file=str(lab/"research-r4/bpe.model"))
    pairs = ([], [])
    for flag, label, raw in corpus(lab):
        yield_to_emulator()
        partner = (train, dev)[flag][len(pairs[flag])]
        target = np.array(tok.encode(label.upper()), dtype=np.int64)
        if not np.array_equal(partner["target"],target):
            raise ValueError("Unexpected source order")
        feats = fbank(np.pad(raw,(3200,0)))
        x, size = encoder.run(None,{"x":feats[None], "x_lens":np.array([len(feats)],np.int64)})
        enc = x[0,:int(size[0])]
        history = np.r_[-1,0,target].astype(np.int64)
        dec, = decoder.run(None,{"y":np.stack([history[i:i+2] for i in range(len(target)+1)])})
        h = np.tanh(enc[:,None,:]+dec[None])
        logits, = joiner.run(None,{"encoder_out":np.repeat(enc,len(dec),axis=0),
                                  "decoder_out":np.tile(dec,(len(enc),1))})
        logits = logits.reshape(len(enc),len(dec),-1)
        row = dict(target=target, h=h, blank=logits[:,:,0].copy(), dev=np.array(flag),
                   selected=logits[:,:,TARGET], emitted=logits[:,np.arange(len(target)),target],
                   mapping=partner["mapping"])
        logits[:,:,TARGET] = -np.inf
        mx = logits.max(axis=2)
        row["other"] = mx + np.log(np.exp(logits-mx[:,:,None]).sum(axis=2))
        validate_row(row,flag,target)
        pairs[flag].append(row)
    if tuple(map(len,pairs))!=(366,89):
        raise ValueError("Mixed split")
    return pairs


def fit(lab):
    dest = (lab/"research-r4-v6").resolve()
    if dest.parent!=lab or lab.is_relative_to(REPO):
        raise ValueError("External lab required")
    dest.mkdir(exist_ok=True)
    _, model, _, v3, scale, init, train, dev, contrast = inputs(lab)
    source = lab/"research-r4-v5/candidate-v5.onnx"
    if sha(source)!=V5:
        raise ValueError("Unexpected prior")
    net = onnx.load(source,load_external_data=False)
    data = arrays(net)
    weights = data[WEIGHT][:,TARGET].astype(float)
    init[:-1] += (weights-v3[WEIGHT][:,TARGET])*scale
    train2, dev2 = aligned(lab,model,train,dev)
    samples = [[],[],[]]
    for index, pair in enumerate(zip(train,train2,strict=True)):
        if index%16==0:
            yield_to_emulator()
        # Penalize differences in projected logits between alignments.
        views = [[[],[],[]] for _ in range(2)]
        for row,view in zip(pair,views):
            fit_rows(row,init,False,view)
        for k, (a,b) in enumerate(zip(*views)):
            for (u,y),(v,z) in zip(a,b,strict=True):
                samples[k].extend([(u,y),(v,z),(2*(u-v),0.)])
    for r in contrast:
        fit_rows(r,init,True,samples)
        fit_rows(r,init,True,samples)
    grid, updates = [], {}
    for radius in [0.,.25,.5,1.]:
        _, delta = ridge(samples,radius,scale)
        updates[radius] = delta
        state = init+delta*scale
        grid.append((radius,np.count_nonzero(delta),mean(dev,state),mean(dev2,state),mean(contrast,state)))
        print(grid[-1],flush=True)
    chosen = min((g for g in grid if all(g[i]<=grid[0][i] for i in (2,3,4))),
                 key=lambda g:max(g[2],g[3]))
    buf = io.StringIO()
    writer=csv.writer(buf,lineterminator="\n")
    writer.writerow(["radius","changes","devFirst","devSecond","contrast"])
    writer.writerows(grid)
    report=dest/"grid.csv"
    if not report.exists():
        with report.open("x", newline="") as f:
            f.write(buf.getvalue())
    if report.read_text()!=buf.getvalue():
        raise ValueError("Different training metrics")
    if not chosen[0]:
        raise ValueError("No gain across both alignments")
    weights += updates[chosen[0]][:-1]
    if np.abs(weights).max()>127:
        raise ValueError("Out of INT8 range")
    data[WEIGHT][:,TARGET] = weights.astype(np.int8)
    for arr in net.graph.initializer:
        if arr.name==WEIGHT:
            arr.CopyFrom(onnx.numpy_helper.from_array(data[WEIGHT],name=WEIGHT))
    payload = net.SerializeToString()
    out = dest/"candidate-v6.onnx"
    if not out.exists():
        with out.open("xb") as f:
            f.write(payload)
    if sha(out)!=hashlib.sha256(payload).hexdigest():
        raise ValueError("Changed weights")
    print("selected",chosen[0],check_export(model/"r4-joiner.onnx",out),sha(out))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    fit(cli.parse_args().lab.resolve())
