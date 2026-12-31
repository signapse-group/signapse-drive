"""Combine all aggregate FOSD screens. Reject mixed, repeated or incomplete runs."""
import csv
from pathlib import Path
import sys

PIN = "c6d9f8f5d64619297515013238a00e4e42008aee6039adc9054109865ad60f7b"
MODELS = ("R", "V4c", "V5", "V6", "V5-ort", "V6-ort")


def collect(folder):
    reference = {}
    for model in MODELS:
        with (folder/f"{model}.csv").open(encoding="utf-8-sig") as f:
            data = list(csv.DictReader(f))
        if len(data) != 10:
            raise ValueError("Missing groups")
        for mode in ("clean", "noise10"):
            subset = [r for r in data if r["mode"] == mode]
            if len(subset) != 5 or len({r["group"] for r in subset}) != 5:
                raise ValueError("Missing or repeated group")
            for row in subset:
                counts = tuple(int(row[k]) for k in ("cases", "samples", "words"))
                if (row["model"] != model or row["manifest"] != PIN
                        or reference.setdefault(row["group"], counts) != counts):
                    raise ValueError("Different inputs")
            totals = {k:sum(int(row[k]) for row in subset)
                      for k in ("cases","samples","words","errors","exact","musicError")}
            if (totals["cases"],totals["samples"],totals["words"]) != (37,2115648,410):
                raise ValueError("Changed label set")
            yield dict(model=model, mode=mode, **totals,
                       werPct=round(100*totals["errors"]/totals["words"], 3), manifest=PIN)


if __name__ == "__main__":
    rows = list(collect(Path(sys.argv[1])/"research-data-v6"))
    writer = csv.DictWriter(sys.stdout, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
