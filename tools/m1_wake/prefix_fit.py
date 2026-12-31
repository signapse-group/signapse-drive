"""Tune two VI joiner columns with a two-piece RNN-T prefix loss.
The absorbing final state ignores speech after the supervised prefix.
"""
import os,sys
from alignment import REPO, digest, np
from fit import PIN,from_folder,parse,order
from vn_wake import LABELS,kind
from pathlib import Path
import argparse,csv,gc,hashlib,json,re,unicodedata,zipfile
import onnx
import sentencepiece
from pipeline_samples import noise

os.environ["DRIVE_R4_AFFINITY"]=str(1<<int(os.environ.get("M1_WAKE_CPU",min(6,(os.cpu_count() or 1)-1))))
sys.path.insert(0,str(REPO/"tools/m1_r4"))
from adapt import fbank,session,BPE
from train import alignment

TARGET=np.array([285,110])
WEIGHT="output_linear.weight_quantized"
JOIN="joiner-epoch-12-avg-8.int8.onnx"
DEC="decoder-epoch-12-avg-8.onnx"
ENC="6d1cdfc4095c74ec87a656b1c808c23f5c3917f1e9ad4b9e3be5aa36044ab887"


def paths(root):
    folder=root/"sherpa-onnx-zipformer-vi-int8-2025-04-20"
    work=root/"research-wake-v8"
    if root.is_relative_to(REPO) or work.resolve().parent!=root:
        raise ValueError("Private Lab required")
    pins={r.split()[1]:r.split()[0] for r in (REPO/"app/src/main/assets/models.sha256").read_text().splitlines()}
    for key in (JOIN,DEC,"tokens.txt"):
        if digest(folder/key)!=pins[key]:
            raise ValueError("Changed VI files")
    if digest(folder/"bpe.model")!=BPE or digest(root/"extended.onnx")!=ENC:
        raise ValueError("Changed VI encoder or tokenizer")
    work.mkdir(exist_ok=True)
    return folder,work


def recordings(root,tokenizer):
    # Reproduce only the first two VN-SLU batches from train metadata.
    # No eval metadata, speaker identifiers or recognized text is exported.
    meta=root/"vnslu/train.jsonl"
    if digest(meta)!=LABELS["train"]:
        raise ValueError("Unexpected train labels")
    queues={k:[] for k in ("call","embedded","rival","other")}
    for line in meta.read_text(encoding="utf8").splitlines():
        if not line.strip():
            continue
        item=json.loads(line)
        tag=kind(item["sentence"])
        if tag:
            words=" ".join(re.findall(r"[^\W_]+",unicodedata.normalize("NFC",item["sentence"].upper())))
            queues[tag].append((hashlib.sha256(item["file"].encode()).digest(),words))
    for q in queues.values():
        q.sort(reverse=True)
    seen=set()
    rng=np.random.default_rng(8192)
    for n,pin in enumerate(PIN,1):
        archive=root/f"vnslu/calls{n}.zip"
        if digest(archive)!=pin:
            raise ValueError("Different recordings")
        b=f"vnslu-calls{n}-vi-r4-opt-PREFIX-1-01"
        index=next(r for r in from_folder(root/"m15-r-humanwake") if r["batch"]==b)
        if index["inputSha"].lower()!=pin:
            raise ValueError("Changed VAD manifest")
        cases=parse(root/"m15-r-humanwake"/(b+".txt"))[-1]
        with zipfile.ZipFile(archive) as z:
            for i,(case,tag) in enumerate(zip(cases,order(n),strict=True)):
                text=queues[tag].pop()[1]
                label=np.array(tokenizer.encode(text)[:2],dtype=np.int64)
                if len(label)!=2 or label.min()<3 or np.array_equal(label,TARGET)!=(tag in ("call","rival")):
                    raise ValueError("Incomplete or changed label")
                raw=z.read(f"{i+2}.wav")[44:]
                key=hashlib.sha256(raw).digest()
                if key in seen:
                    raise ValueError("Repeated waveform")
                seen.add(key)
                x=np.frombuffer(raw,"<i2").astype("f")/32768
                start=max(0,int(case["speechStart"]))
                for noisy,y in enumerate([x,noise(x,rng)]):
                    cut=y[max(0,start-24000):start+24800]
                    audio=np.pad(cut,(max(0,24000-start),0))
                    yield n,noisy,label,audio.astype("f")


def prepare(root,folder):
    tokenizer=sentencepiece.SentencePieceProcessor(model_file=str(folder/"bpe.model"))
    if tokenizer.encode("TRỢ LÝ ƠI")!=[285,110,205,993,114]:
        raise ValueError("Wrong token contract")
    enc,dec,joint=[session(p) for p in (root/"extended.onnx",folder/DEC,folder/JOIN)]
    for n,noisy,label,x in recordings(root,tokenizer):
        feats=fbank(x)
        z,lens=enc.run(None,{"x":feats[None],"x_lens":np.array([len(feats)],np.int64)})
        e=z[0,:int(lens[0])]
        d,=dec.run(None,{"y":np.array([[-1,0],[0,label[0]]],np.int64)})
        h=np.tanh(e[:,None,:]+d[None,:,:])
        logits,=joint.run(None,{"encoder_out":np.repeat(e,2,axis=0),"decoder_out":np.tile(d,(len(e),1))})
        logits=logits.reshape(len(e),2,-1)
        sel=logits[:,:,TARGET]
        blank=logits[:,:,0]
        actual=logits[:,np.arange(2),label]
        logits[:,:,TARGET]=-np.inf
        m=logits.max(axis=2)
        other=m+np.log(np.exp(logits-m[:,:,None]).sum(axis=2))
        yield n,noisy,(h,sel,blank,actual,other,np.argwhere(label[:,None]==TARGET),np.array_equal(label,TARGET))


def loss(row,w):
    h,sel,blank,actual,other,mapping,_=row
    score=sel+h@w
    norm=np.logaddexp(other,np.logaddexp.reduce(score,axis=2))
    emit=actual.astype(float)
    for u,k in mapping:
        emit[:,u]=score[:,u,k]
    # After the first two pieces, probability of *any* suffix is 1.
    z,p0,p1=alignment(np.pad(blank-norm,((0,0),(0,1))),emit-norm)
    grad=np.exp(score-norm[:,:,None])*(p0[:,:2]+p1)[:,:,None]
    for u,k in mapping:
        grad[:,u,k]-=p1[:,u]
    return -z,h.reshape(-1,512).T@grad.reshape(-1,2)


def fit(root):
    folder,work=paths(root)
    train,dev=[],[]
    for n,noisy,row in prepare(root,folder):
        (train if n==1 else dev).append(row)
    if len(train)!=156 or len(dev)!=156:
        raise ValueError("Incomplete split")
    gc.collect()
    net=onnx.load(folder/JOIN,load_external_data=False)
    arrays={p.name:onnx.numpy_helper.to_array(p).copy() for p in net.graph.initializer}
    scale=float(arrays["output_linear.weight_scale"].item())
    old=arrays[WEIGHT][:,TARGET].astype(float)
    w=np.zeros_like(old)
    m=np.zeros_like(old)
    v=np.zeros_like(old)
    rng=np.random.default_rng(2208)
    step=0
    results=[]
    for epoch in range(9):
        if epoch:
            perm=rng.permutation(len(train))
            for i in range(0,len(train),24):
                group=perm[i:i+24]
                step+=1
                g=sum(loss(train[j],w)[1] for j in group)/len(group)+w
                m=.9*m+.1*g
                v=.999*v+.001*g*g
                w-=.001*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
        q=np.clip(old+np.rint(w/scale),-127,127)-old
        nll=np.array([loss(row,q*scale)[0] for row in dev])
        pos=np.array([x[-1] for x in dev])
        metrics=[epoch,np.count_nonzero(q),nll.mean(),nll[pos].mean(),nll[~pos].mean(),nll[::2].mean(),nll[1::2].mean()]
        results.append(metrics)
        print(*metrics,flush=True)
        if not epoch:
            best=metrics
            chosen=q
        elif metrics[4]<=results[0][4]+.005 and metrics[2]<best[2]:
            best=metrics
            chosen=q
    if not best[0]:
        raise ValueError("No safe dev improvement")
    path=work/"prefix-training.csv"
    if not path.exists():
        with path.open("x",newline="") as f:
            writer=csv.writer(f,lineterminator="\n")
            writer.writerow(["epoch","changed","devNll","positive","other","clean","noisy"])
            writer.writerows(results)
    arrays[WEIGHT][:,TARGET]=(old+chosen).astype(np.int8)
    tensor=next(t for t in net.graph.initializer if t.name==WEIGHT)
    tensor.CopyFrom(onnx.numpy_helper.from_array(arrays[WEIGHT],name=WEIGHT))
    onnx.checker.check_model(net)
    data=net.SerializeToString()
    out=work/JOIN
    if not out.exists():
        with out.open("xb") as f:
            f.write(data)
    if out.read_bytes()!=data:
        raise ValueError("Changed existing export")
    print("selected",best[0],digest(out))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("lab",type=Path)
    fit(cli.parse_args().lab.resolve())
