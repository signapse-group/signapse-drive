"""Opt-in extension to a V4cdual snapshot. Changes only the ONSET route."""
import argparse
from pathlib import Path
from stage_hybrid import HERE, REPO, SOURCE, patch


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError("Unexpected source layout: " + old)
    return src.replace(old, new)


def align(src):
    src = replace(src, "class HybridWake(file: File)", "class HybridWake(file: File, private val align: Boolean = false)")
    return replace(src, "if (supported[0] && supported[1]) pending = onset", """// The teacher still needs two initial scores and quiet history.
                        // Require both CNNs over the same two adjacent windows.
                        if ((supported[0] && supported[1]) || (align &&
                            ((supported[1] && supported[2]) || (supported[2] && supported[3])))) {
                            pending = onset
                        }""")


def stream(src):
    src = replace(src, 'HybridWake(File(file.parentFile, "temporal.f32"))',
                  'HybridWake(File(file.parentFile, "temporal.f32"), align = true)')
    src = replace(src, "var temporalHits = 0", "var temporalHits = 0\n    var duplicateSkips = 0")
    src = replace(src, "            if (tick == checkAt) {", """            if (tick == checkAt && start < lastWake + 200) {
                // The common onset cooldown already bars acceptance of this proposal.
                // Discard both initial and extended R windows before acquiring ASR.
                duplicateSkips++
                if (!extending) next = tick + 100
                extending = false
                checkAt = -1
                continue
            }
            if (tick == checkAt) {""")
    return replace(src, '" temporalAsr=', '" duplicateSkips=$duplicateSkips temporalAsr=')


def stage(repo):
    folder = (repo/SOURCE).resolve()
    w, h = folder/"WakeStream.kt", folder/"HybridWake.kt"
    if folder.is_relative_to(REPO) or any(t.is_symlink() or t.stat().st_nlink != 1 for t in (w, h)):
        raise ValueError("Expected private snapshot")
    original = (HERE/h.name).read_text(encoding="utf8")
    current = patch((REPO/SOURCE/w.name).read_text(encoding="utf8"))
    if h.read_text(encoding="utf8") != original or w.read_text(encoding="utf8") != current:
        raise ValueError("Run after stage_hybrid.py and never overwrite modified files")
    revised_w, revised_h = stream(current), align(original)
    w.write_text(revised_w, encoding="utf8")
    h.write_text(revised_h, encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("snapshot", type=Path)
    stage(cli.parse_args().snapshot)
