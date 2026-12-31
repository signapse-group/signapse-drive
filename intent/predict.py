"""Reference inference for Signapse Drive Intent VI. Raw predictions, no dispatch."""
from array import array
from collections import Counter
import json
import math
import sys
from dataset import ROOT, norm


class IntentVI:
    def __init__(self, folder=ROOT / "models"):
        meta = json.loads((folder / "svm.json").read_text(encoding="utf8"))
        self.labels = meta["labels"]
        self.index = {t:i for i,t in enumerate(meta["features"])}
        self.w = array("f", (folder / "svm.f32").read_bytes())
        if sys.byteorder != "little":
            self.w.byteswap()
        if len(self.w) != len(self.index)*(1+len(self.labels))+len(self.labels):
            raise ValueError("Inconsistent model files")

    def predict(self, text):
        tokens = norm(text).split()
        counts = Counter(tokens + [a+" "+b for a,b in zip(tokens, tokens[1:])])
        values = [(self.index[t], (1+math.log(c))*self.w[self.index[t]])
                  for t,c in counts.items() if t in self.index]
        length = math.sqrt(sum(v*v for _,v in values)) or 1
        n = len(self.index)
        def score(k):
            offset = n + len(self.labels) + k*n
            return self.w[n+k] + sum(self.w[offset+i]*v for i,v in values)/length
        return self.labels[max(range(len(self.labels)), key=score)]


if __name__ == "__main__":
    model = IntentVI()
    for text in sys.argv[1:]:
        print(model.predict(text))
