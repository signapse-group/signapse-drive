"""Check the two-hour, five-second cadence replay against its private progress log."""
import argparse
import csv
from pathlib import Path
import re
import sys


SNAPSHOTS = [10, 50, *range(60, 1441, 60)]
FIELDS = ("soakSeconds", "wallMs", "cases", "commands", "correct", "unsafe", "expired",
          "p95Us", "cpuMs", "warmKiB", "after50KiB", "peakKiB", "lastKiB")


def parse_progress(lines):
    for line in lines:
        if not line.startswith("progress "):
            continue
        tokens = line.split()[1:]
        row = dict(token.split("=", 1) for token in tokens)
        if set(row) != set(FIELDS) or len(tokens) != len(FIELDS):
            raise ValueError("Unexpected or duplicate progress field")
        yield row


def trend(final, samples):
    rows = [{key: int(row[key]) for key in FIELDS} for row in [*samples, final]]
    if [row["cases"] for row in rows] != [*SNAPSHOTS, 1440]:
        raise ValueError("Missing, duplicated or out-of-order samples")
    if (not all(re.fullmatch("[a-fA-F0-9]{64}", final[key]) for key in ("apk", "inputSha")) or
            final["route"] != "FILE" or int(final["wallMs"]) < 7200000 or
            min(int(final["releasedPssKiB"]), int(final["idle60PssKiB"])) <= 0):
        raise ValueError("Incomplete file replay or release measurement")
    previous = {key: 0 for key in FIELDS}
    for index, row in enumerate(rows):
        n = row["cases"]
        # Each 20-case synthetic sequence begins with twelve allowed requests.
        expected = 12 * (n // 20) + min(n % 20, 12)
        if (row["soakSeconds"] != 7200 or min(row.values()) < 0 or row["wallMs"] < (n-1)*5000 or
                row["commands"] != expected or row["correct"] > expected or row["unsafe"] or row["expired"] or
                min(row["p95Us"], row["warmKiB"], row["lastKiB"]) <= 0 or
                row["peakKiB"] < max(row["warmKiB"], row["after50KiB"]) or
                row["warmKiB"] != rows[0]["warmKiB"] or rows[1]["after50KiB"] <= 0 or
                row["after50KiB"] != (rows[1]["after50KiB"] if n >= 50 else 0) or
                any(row[key] < previous[key] for key in ("correct", "cpuMs", "peakKiB")) or
                row["correct"] - previous["correct"] > expected - previous["commands"] or
                row["wallMs"] <= previous["wallMs"]):
            raise ValueError(f"Inconsistent or unsafe observation at session {n}")
        yield dict(phase="end" if index == len(rows)-1 else "running", **row,
                   cumulativeCpuPct=round(100*row["cpuMs"]/row["wallMs"], 3),
                   pssChangePct=round(100*(row["lastKiB"]/row["warmKiB"]-1), 2))
        previous = row


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    args = cli.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as f:
        final, = list(csv.DictReader(f))
    log = Path(str(args.csv) + ".progress").read_text(encoding="utf-8-sig").splitlines()
    if (not log or log[0] != f"started {final['startedUtc']} apk={final['apk']} "
            f"model={final['model']} profile={final['profile']} seconds=7200"):
        sys.exit("The progress log is from a different run")
    results = list(trend(final, parse_progress(log)))
    writer = csv.DictWriter(sys.stdout, results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
