"""Summarize anonymous M1 reports. Error rates use pooled edit counts."""
from pathlib import Path
from statistics import median
import math
import sys


def summarize(path):
    header, profile, *lines = filter(None, path.read_text(encoding="utf8").splitlines())
    rows = [dict(token.split("=") for token in line.split()) for line in lines]

    def total(key):
        return sum(int(row[key]) for row in rows)

    times = sorted(int(row["decodeMs"]) for row in rows)
    print(path.name, header.split()[2], len(rows), "clips",
          f'{total("errors")}/{total("words")} WER={100*total("errors")/total("words"):.2f}%',
          f'{total("charErrors")}/{total("chars")} CER={100*total("charErrors")/total("chars"):.2f}%',
          "exact", sum(r["errors"] == "0" for r in rows),
          "empty", sum(r["empty"] == "true" for r in rows),
          "p50", median(times), "p95", times[math.ceil(len(times)*.95)-1],
          "RTF", round(sum(times)/total("durationMs"), 3),
          "CPUms", total("cpuMs"),
          "PSS MiB", round(max(int(r["pssKiB"]) for r in rows)/1024, 1))
    if path.name.startswith("commands-"):
        for name, part in (("eSpeak", rows[:7]), ("Piper", rows[7:])):
            print(name, "positive", sum(r["match"] == "true" for r in part[:5]),
                  "negative", sum(r["match"] == "true" for r in part[5:]))


if __name__ == "__main__":
    for batch in ("commands", "dev", "test"):
        for file in sorted(Path(sys.argv[1]).glob(batch+"-*.txt")):
            summarize(file)
