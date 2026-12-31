"""Extend the second ONSET ASR history in a staged stream. DTW and CNN stay intact."""
import argparse
from pathlib import Path
from stage_aligned import SOURCE, REPO, patch, stream, replace


def lead(src):
    return replace(src,
        "val count = (tick + 1 - maxOf(0, start - 80)).coerceAtMost(260)",
        """val longHistory = fromOnset && extending
                val history = if (longHistory) 150 else 80
                val count = (tick + 1 - maxOf(0, start - history)).coerceAtMost(if (longHistory) capacity else 260)""")


def stage(repo):
    target = (repo/SOURCE).resolve()/"WakeStream.kt"
    if target.is_relative_to(REPO) or target.is_symlink() or target.stat().st_nlink != 1:
        raise ValueError("Expected external study copy")
    expected = stream(patch((REPO/SOURCE/target.name).read_text(encoding="utf8")))
    if target.read_text(encoding="utf8") != expected:
        raise ValueError("Expected exact staged alignment")
    target.write_text(lead(expected),encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("snapshot", type=Path)
    stage(cli.parse_args().snapshot)
