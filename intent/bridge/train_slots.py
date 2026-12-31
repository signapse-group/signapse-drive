"""Train token emissions and tag transitions from the training families only."""
from collections import Counter
import csv
from pathlib import Path
from math import log
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from dataset import VALUES, norm

OUTPUT = ROOT / "resources" / "drive-slots.weights"


def training():
    values = {k: v.split("|")[0].split(",") for k, v in VALUES.items()}
    # Additional synthetic training entities, independent of the test families.
    values["app"] += ["spotify", "youtube", "bản đồ"]
    values["poi"] += ["cây xanh", "trạm nghỉ", "quán trà"]
    # Paired wrappers keep augmented utterances separate from the original test split.
    frames = ["{}", "{}", "cho anh {} nhé", "giúp tôi {} nha", "bạn ơi {} đi",
              "em ơi {} giúp anh", "làm ơn {} giùm mình", "anh nhờ {} giúp tôi",
              "bạn ơi {} cho anh", "cho tôi {} với", "giúp mình {} đi", "mình muốn {} nhé"]
    values["place"] += ["bến xe miền đông", "trường đại học", "thành phố vinh", "hồ gươm"]
    for path, limit in (("patterns.txt", 10), ("v3/more.txt", None), ("bridge/slot-train.txt", None)):
        for line in (ROOT.parent / path).read_text(encoding="utf8").splitlines():
            label, *families = line.split("|")
            if label == "SEEK":
                continue  # The original families lack direction annotations.
            for family in families[:limit]:
                for i, frame in enumerate(frames):
                    before, after = frame.split("{}")
                    tokens = [(w, "F") for w in norm(before).split()]
                    for word in family.split():
                        if word.startswith("{"):
                            kind = word.strip("{}")
                            names = values[kind]
                            tokens.extend((w, "S_" + kind) for w in norm(names[i % len(names)]).split())
                        else:
                            tokens.extend((w, label) for w in norm(word).split())
                    tokens.extend((w, "F") for w in norm(after).split())
                    for j, (word, role) in enumerate(tokens):
                        if role != label:
                            continue
                        left = j > 0 and tokens[j-1][1].split(":")[0] == label
                        right = j+1 < len(tokens) and tokens[j+1][1] == label
                        position = ("I" if right else "E") if left else ("B" if right else "U")
                        tokens[j] = word, label + ":" + position
                    yield tokens


def train():
    counts = Counter()
    totals = Counter()
    for tokens in training():
        for (a, left), (b, right) in zip(tokens, tokens[1:]):
            if ":" in left and ":" in right:
                label = left.split(":")[0]
                counts["B", label, a + "_" + b] += 1
                totals["B", label] += 1
        prev = "^"
        for word, tag in tokens + [("", "$")]:
            counts["T", prev, tag] += 1
            totals["T", prev] += 1
            if word:
                counts["E", tag, word] += 1
                totals["E", tag] += 1
            prev = tag
    return "".join(f"{k} {a} {b} {log(n / totals[k, a]):.7f}\n"
                   for (k, a, b), n in sorted(counts.items()))


if __name__ == "__main__":
    data = train()
    if "--check" in sys.argv:
        # Validation is separate from training. No evaluation text is used to fit weights.
        train_texts = {" ".join(word for word, _ in row) for row in training()}
        with (ROOT.parent / "v3/cases.csv").open(encoding="utf8") as f:
            if any(norm(row[2]) in train_texts for row in csv.reader(f)):
                sys.exit("Slot training overlaps evaluation data")
        if OUTPUT.read_text(encoding="utf8") != data:
            sys.exit("Stale slot model. Retrain with python intent/bridge/train_slots.py")
    else:
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(data, encoding="utf8", newline="\n")
