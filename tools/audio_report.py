"""Summarize M1.1 paired decodes and M1.3 wake probes without displaying speech."""
from pathlib import Path
from math import isfinite
from statistics import median
import sys


def wake_margin(row):
    # Screen the Android distances offline. Reject incomplete or invalid comparisons.
    base, near, joined = (float(row[k]) for k in ("distance", "near", "joined"))
    if not all(isfinite(d) and d >= 0 for d in (base, near, joined)):
        return False
    return (base <= 0.25 and base < near) or (joined <= 0.16 and joined < 0.8 * near)


def summarize(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines:
        raise ValueError("Missing probe report")
    verify = lines[1:2] == ["profile=VERIFY"]
    wake = verify or lines[0].startswith("probeId=")
    if not wake and lines[1:2] != ["profile=AUDIO"]:
        raise ValueError("Expected -WakeSet or -Profile AUDIO")
    data = [dict(field.split("=", 1) for field in line.split()) for line in (lines if wake and not verify else lines[2:])]
    noise = [r for r in data if "noiseId" in r]
    rows = [r for r in data if "noiseId" not in r]
    key = "probeId" if wake else "audioId"
    if not rows or any(int(r[key]) != i for i, r in enumerate(rows)):
        raise ValueError("Missing or unordered probe IDs")
    if wake:
        pos = [r for r in rows if r["positive"] == "true"]
        neg = [r for r in rows if r["positive"] == "false"]
        if (len(pos), len(neg)) != (16, 32):
            raise ValueError("Expected 16 positives and 32 negatives")
        for method in ("hit", "guarded", "dual"):
            print(path.name, f"method={method}", "hits", sum(r[method] == "true" for r in pos), "/ 16",
                  "false matches", sum(r[method] == "true" for r in neg), "/ 32")
        print(path.name, "offline margin hits", sum(map(wake_margin, pos)), "/ 16",
              "false matches", sum(map(wake_margin, neg)), "/ 32")
        if verify:
            if any(r["checked"] != r["dual"] or (r["verified"] == "true" and r["checked"] != "true")
                   for r in rows):
                raise ValueError("Inconsistent wake verifier")
            calls = [int(r["cpuUs"]) for r in rows if r["checked"] == "true"]
            print(path.name, "verified hits", sum(r["verified"] == "true" for r in pos), "/ 16",
                  "false matches", sum(r["verified"] == "true" for r in neg), "/ 32",
                  "ASR calls", len(calls), "median thread CPU ms", median(calls) / 1000 if calls else "n/a")
        return

    def total(field):
        return sum(int(r[field]) for r in rows)

    print(path.name, len(rows), "clips")
    if len(noise) != 3:
        raise ValueError("Missing silence, noise or impulse control")
    for duration in ("650", "450", "Brief"):
        counts = [int(r["segments" + duration]) for r in rows]
        print(duration, "no speech", counts.count(0), "multiple segments", sum(c > 1 for c in counts),
              "false detections on controls", sum(int(r["segments" + duration]) > 0 for r in noise))
    paired = [(int(r["ready650"]) - int(r["ready450"])) / 16 for r in rows
              if r["segments650"] == r["segments450"] == "1"]
    print("Single segment in both", len(paired), "median earlier endpoint (ms)", median(paired) if paired else "n/a")
    trimmed = [r for r in rows if int(r["used"]) < int(r["samples"])]
    print("Shortened", len(trimmed), "removed (ms)", (total("samples") - total("used")) / 16,
          "changed results", sum(r["changed"] == "true" for r in rows))
    print("Errors, original / trial", total("errors"), total("trialErrors"), "of", total("words"), "words")
    print("Decode CPU only on shortened clips (ms)",
          *(sum(int(r[k]) for r in trimmed) / 1000 for k in ("cpuUs", "trialCpuUs")))


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit("Pass report paths from emulator-test.ps1")
    for name in sys.argv[1:]:
        summarize(Path(name))
