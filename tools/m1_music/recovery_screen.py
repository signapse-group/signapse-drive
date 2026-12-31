"""Whole-waveform alignment trial. References are read only after inference.

Run recovery_screen.py LAB v6 vkyc-dev scenario pairs noise pairs-noise
negative negative-noise challenge challenge-noise. Repeat with v5 for the
same comparison. The Android V5 reports supply VAD segment counts and
unchanged signal routing. A supported transcript is not an accepted action.
"""
from recovery import engine, evidence, words, np, sha, sys, Path, batches, fixture, csv, BLOCK, RIVAL, TARGETS
from collections import Counter
import zipfile

BLOCKED=BLOCK|set("dừng tạm ngừng dùng rừng nghe phát bật chuyển bỏ hủy huỷ sai khoan trợ lý ơi".split())
COMPETING=RIVAL|BLOCKED|set("mở tắt giảm thêm chỉ dẫn đi đưa tìm".split())


def extra(first,second,x,decode,support,raised):
    counters=Counter()
    if len(x)>32000 or first==second or len(first)!=len(second) or len(first)<2:
        return counters,None
    if first[1:]!=second[1:] or BLOCKED.intersection(first+second):
        return counters,None
    if first[1:]==["nhạc"] and second in TARGETS and first[0] not in COMPETING:
        if first[0][0]==second[0][0]:
            return counters,None
        main,alt=support(x,TARGETS.index(second),raised)
        if not (.8<=main<=1. and .8<=alt<=1.):
            return counters,None
        target=second
        counters["musicCheck"]+=1
    elif (len(first)>=4 and first[0] in ("dẫn","chỉ") and first[1]=="đường"
          and first[2] in ("đến","tới") and second[0] not in COMPETING):
        target=first
        counters["navCheck"]+=1
    else:
        return counters,None
    for pad in (520,840):
        counters["calls"]+=1
        if decode(x,pad)!=target:
            return counters,None
    return counters,target


def screen(lab,variant,names):
    decode=engine(lab,variant)
    support=evidence(lab)
    root=lab/"research-joint/v5align/cold-ort-BACKGROUND"
    for name,meta,cases in batches([root]):
        if name not in names:
            continue
        path=fixture(lab,name)
        if sha(path)!=meta["inputSha"].lower():
            raise ValueError("Changed recording")
        row=Counter()
        with zipfile.ZipFile(path) as z:
            for i,r in enumerate(cases):
                row["cases"]+=1
                if int(r["segments"])!=1 or int(r["durationMs"])>2000:
                    continue
                x=np.frombuffer(z.read(f"{i}.wav")[44:],"<i2").astype("f")/32768
                if len(x)>32000: continue
                row["eligibleLength"]+=1
                first=decode(x,100)
                if first[1:]!=["nhạc"] and first[:2] not in (["chỉ","đường"],["dẫn","đường"]):
                    continue
                second=decode(x,200)
                stats,candidate=extra(first,second,x,decode,support,r["elevatedFloor"]=="true")
                row.update(stats)
                if candidate is not None:
                    target=words(z.read(f"{i}.ref").decode("utf-8-sig"))
                    row["supported"]+=1
                    row["wrong"]+=int(candidate!=target)
                    row["potential"]+=int(not r["correct"] and candidate==target)
        yield dict(model=variant,fixture=name,**{k:row[k] for k in "cases eligibleLength musicCheck navCheck calls supported wrong potential".split()})


if __name__=="__main__":
    lab=Path(sys.argv[1])
    writer=None
    seen=set()
    failures=0
    for result in screen(lab,sys.argv[2],sys.argv[3:]):
        seen.add(result["fixture"])
        failures+=result["wrong"]
        if writer is None:
            writer=csv.DictWriter(sys.stdout,result,lineterminator="\n")
            writer.writeheader()
        writer.writerow(result)
        sys.stdout.flush()
    if seen!=set(sys.argv[3:]) or not seen or failures:
        sys.exit("Incomplete or unsafe recovery screen")
