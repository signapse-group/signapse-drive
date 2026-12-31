"""Synthetic written Vietnamese. Never read recordings or ASR transcripts."""
from pathlib import Path
import csv
import random
import re
import unicodedata

ROOT = Path(__file__).resolve().parent
SAFE = {"NEGATE", "CANCEL", "OUT_OF_SCOPE"}
VALUES = {
    "app": "zalo,chrome,vietmap,vlc,radio,netflix,gmail,google,facebook,nhạc của tui|viber,telegram|waze,tiktok",
    "place": "sân bay,đà nẵng,chợ bến thành,bến xe,huế,hồ tây,nha trang,hải phòng,quận một,bệnh viện bạch mai|đà lạt,hội an|cần thơ,bến nhà rồng",
    "poi": "quán phở,quán cà phê,nhà hàng,bãi đỗ xe,khách sạn,hiệu thuốc,trạm xăng,trạm sạc,bệnh viện,siêu thị|bãi giữ xe,quán bún|tiệm sửa xe,nhà thuốc",
    "artist": "mỹ tâm,hà anh tuấn,đen vâu,đan trường,trịnh công sơn,lệ quyên,hoàng thùy linh,soobin,đức phúc,quang lê|tóc tiên,tuấn hưng|bằng kiều,khánh ly",
    "song": "diễm xưa,nối vòng tay lớn,hạ trắng,nắng ấm xa dần,em gái mưa,lạc trôi,đường về nhà,biển nhớ,cơn mưa ngang qua,một nhà|cát bụi,mắt biếc|nàng thơ,phố xa",
    "topic": "hài,hoạt hình,bóng đá,du lịch,thể thao,ca nhạc,nấu ăn,hành động,thiên nhiên,tài liệu|phiêu lưu,kinh dị|đua xe,khoa học",
    "num": "10,20,40,50,60,70,80,90,mười,hai mươi|25,35|15,45",
}
FRAMES = ["{}", "{} nhé", "{} đi", "giúp tôi {}", "{} giúp anh", "em ơi {}",
          "làm ơn {}", "{} giùm mình", "bạn ơi {}", "{} nha",
          "phiền bạn {}", "này {}", "{} với", "trợ lý ơi {}", "{} giùm với",
          "{} giúp tôi nhé", "anh nhờ em {}", "nè {}", "giúp mình {} đi", "này bạn {}"]


def norm(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", text.lower())))


def generate():
    rng = random.Random(42)
    rows, seen, labels, cores = [], set(), set(), set()

    def add(split, label, group, text):
        x = norm(text)
        if not x or x in seen:
            raise ValueError((group, text))
        seen.add(x)
        rows.append((split, label, group, x))

    for line in (ROOT / "patterns.txt").read_text(encoding="utf8").splitlines():
        label, *patterns = line.split("|")
        assert label not in labels and len(patterns) == 19, label
        labels.add(label)
        for i, template in enumerate(patterns):
            assert template not in cores, template
            cores.add(template)
            part = 0 if i < 10 else 1 if i < 13 else 2
            split = ["train", "dev", "test"][part]
            group = f"{label}-{i:02}"
            values = {k: v.split("|")[part].split(",") for k, v in VALUES.items()}
            for items in values.values():
                rng.shuffle(items)
            frames = ["{}"]
            if not part:
                # Vary the slot itself rather than always padding a named command.
                frames = ["{}"] * 10 if "{" in template else ["{}"] + rng.sample((["{} nhé","{} nha","nè {}","này {}","bạn ơi {}","em ơi {}","trợ lý ơi {}","này bạn {}","à {}","ừ {}","này em {}"] if label in SAFE or any(t in template for t in ("quá","nào","hơi")) else FRAMES[1:]), 9)
            for j, frame in enumerate(frames):
                text = template.format(**{k: v[j] for k, v in values.items()})
                add(split, label, group, frame.format(text))
    assert len(labels) == 32
    # Separate paired stress cases. Never use these to select hyperparameters.
    positives = [(y, g, x) for s, y, g, x in rows if s == "test" and y not in SAFE]
    for i, (y, group, text) in enumerate(positives):
        prefix = ["đừng có ", "không cần phải ", "thôi khỏi ", "chưa cần ", "chớ có ", "tôi không muốn "][i % 6]
        add("stress", "NEGATE", group, prefix + text)
    for i in range(0, len(positives), 6):
        _, g, x = positives[i]
        add("stress", "OUT_OF_SCOPE", g, x + " rồi " + positives[(i + 36) % len(positives)][2])
    with (ROOT / "dataset.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["split", "intent", "pattern", "text"])
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    print(len(generate()))
