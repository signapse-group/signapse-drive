import csv
import random
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dataset import norm, SAFE, VALUES


def lines(name):
    return [s.split("|") for s in name.read_text(encoding="utf8").splitlines()]


def write(name, rows):
    with (HERE/name).open("w", newline="", encoding="utf8") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


def build():
    rng = random.Random(2026)
    with (HERE.parent/"dataset.csv").open(encoding="utf8") as f:
        data = [(s,y,g,t,"") for s,y,g,t in list(csv.reader(f))[1:]]
    seen = {r[3] for r in data}
    labels = sorted({r[1] for r in data})
    for y,*texts in lines(HERE/"fresh.txt"):
        for t in texts:
            x,_,slot = t.partition("=")
            assert norm(x) not in seen and y in labels, x
            data.append(("fresh",y,"new",norm(x),slot))
            seen.add(norm(x))
    for t in ["dùng nhạc","đừng nhạc","nhạc","đưng mở nhạc","đừng tắt nhạc",
              "xin đừng mở spotify","dung nhac","mo nhac hay dung nhac",
              "tăng tiếng và mở video","về nhà sau đó mở nhạc","bật đèn pha",
              "mở máy lạnh","tắt điều hòa xe","dừng hay phát nhạc","đừng có bật tiếng",
              "tôi không bảo mở nhạc","giảm rồi tăng độ sáng","thôi đừng dẫn đường"]:
        assert t not in seen
        seen.add(t)
        data.append(("risk","OUT_OF_SCOPE","block",t,""))
    base = {y:p[:10] for y,*p in lines(HERE.parent/"patterns.txt")}
    extra = {y:p for y,*p in lines(HERE/"extra.txt")}
    vals = {k:v.split("|")[0].split(",") for k,v in VALUES.items()}
    prefixes = ["","","","em","giúp anh","cho mình","bạn ơi","trợ lý","này em","giúp tôi",
                "làm ơn","anh nhờ","bạn giúp mình","phiền em","này","em ơi","ừ"]
    tails = ["","","","đi em","nhé","một chút","giùm tôi","nha","giúp mình với","cho anh",
             "đi nào","ngay","với","giùm","giúp mình nha","cho tôi nhé","hộ anh cái"]
    def sample(y):
        t = rng.choice(base[y]+extra[y]*3)
        return t.format(**{k:rng.choice(v) for k,v in vals.items()})
    for y in labels:
        for j in range(300):
            for attempt in range(500):
                t = sample(y)
                if y=="NEGATE" and j%4:
                    t = rng.choice(["đừng","khỏi","không được","chưa cần","chớ","không muốn"])+" "+sample(rng.choice(sorted(set(labels)-SAFE)))
                if y=="OUT_OF_SCOPE" and j%3==0:
                    a,b = rng.sample(sorted(set(labels)-SAFE),2)
                    t = sample(a)+rng.choice([" rồi "," và "," sau đó "])+sample(b)
                p,q = rng.choice(prefixes),rng.choice(tails)
                if y in SAFE or "quá" in t:
                    p,q = rng.choice(["","à","này","này bạn","trợ lý ơi","em ơi","ừ"]),rng.choice(["","nhé","nha","đấy","đó","cơ","thôi"])
                x = norm(f"{p} {t} {q}")
                group="aug"
                if j%5==0:
                    group="noise"
                    w=x.split()
                    i=rng.randrange(len(w))
                    w[i]="".join(c for c in unicodedata.normalize("NFD",w[i]) if not unicodedata.combining(c)).replace("đ","d")
                    x=" ".join(w).replace("spotify","xờ po ti fai").replace("wi fi","wifi").replace("youtube","du túp").replace("bluetooth","blu tút")
                if x not in seen:
                    seen.add(x)
                    data.append(("train",y,group,x,""))
                    break
            else:
                raise ValueError(y)
    write("dataset.csv",[("split","intent","source","text","slot")]+data)
    return data
