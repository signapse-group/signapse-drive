"""Check the two frozen M1 baselines, including both routes. No recognized text is exported."""
import argparse
import csv
from pathlib import Path
import sys

from regression import evaluate


ROOT = Path(__file__).resolve().parents[1] / "emulator"


def compare(files, wake):
    keys = ("fixture", "group")
    for label, baseline in (("L", "M1-baseline.csv"), ("R", "M1-reference-r.csv")):
        with (ROOT / baseline).open(encoding="utf-8-sig") as f:
            expected = {row["fixture"]: row["route"] for row in csv.DictReader(f)}
        if len(expected) != 66:
            raise ValueError("Incomplete reference")
        rows = []
        for folder, route in ((files, "FILE"), (wake, "WAKE")):
            sample = list(evaluate(ROOT/baseline, [folder], True))
            if {r["fixture"] for r in sample} != {k for k, v in expected.items() if v == route}:
                raise ValueError("Missing or mixed route")
            rows.extend(sample)
        if len({tuple(r[k] for k in keys) for r in rows}) != len(rows) or len(rows) != 215:
            raise ValueError("Repeated or missing groups")
        if sum(r["cases"] for r in rows) != 4959 or sum(r["eligible"] for r in rows) != 1269:
            raise ValueError("Changed denominators")
        for r in rows:
            yield dict(reference=label, **r)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("files", type=Path)
    cli.add_argument("wake", type=Path)
    args = cli.parse_args()
    apks = set()
    for path in (args.files, args.wake):
        with (path / "manifest.csv").open(encoding="utf-8-sig") as f:
            apks.update(row["apk"] for row in csv.DictReader(f))
    if len(apks) != 1:
        cli.error("Require a single candidate APK across both routes")
    rows = list(compare(args.files, args.wake))
    writer = csv.DictWriter(sys.stdout, ["apk", *rows[0]], lineterminator="\n")
    writer.writeheader()
    writer.writerows(dict(apk=next(iter(apks)), **r) for r in rows)
    if any(r["status"] == "BLOCK" for r in rows):
        sys.exit("Unsafe candidate")
    for name in ("L", "R"):
        print(name, sum(r["reference"] == name and r["status"] == "WARN" for r in rows),
              "groups need review", file=sys.stderr)


if __name__ == "__main__":
    main()
