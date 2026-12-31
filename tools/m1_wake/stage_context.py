"""Opt-in retry extension after stage_retry.py. Never affects PREFIX recordings."""
import argparse
from pathlib import Path
from stage_retry import SOURCE, REPO, lead, stream, patch, retry, replace


def extend(src,trial="true"):
    src=replace(src,"val capacity = 330",
                f"""val liveContext = {trial}
    val capacity = if (liveContext) 410 else 330
    var delayed = -1
    var delayedStarts = 0
    var delayedChecks = 0""")
    src=replace(src,"temporal?.reset()", """temporal?.reset()
                    delayed = -1""")
    src=replace(src,"val cnn = temporal?.advance(ring, offset, tick) ?: -1", """val freshOnset = temporal?.advance(ring, offset, tick) ?: -1
            // A new CNN proposal requires 175 ticks, longer than this 80 tick wait.
            val late = delayed >= 0 && tick + 1 == delayed + 255
            check(!late || freshOnset < 0)
            val cnn = if (late) delayed else freshOnset
            if (late) delayed = -1""")
    src=replace(src,"val begin = end - minOf(tick+1, 325)*160",
                "val begin = end - minOf(tick+1, if (late) 405 else 325)*160")
    src=replace(src,"""                temporalAsr++
                candidates++""","""                if (late) delayedChecks++ else {
                    temporalAsr++
                    candidates++
                }""")
    src=replace(src,"""                val direct = confirmPair(false)
                if (direct || (broadbandWake(short) && confirmPair(true))) {""","""                val direct = !late && confirmPair(false)
                val noisy = !late && !direct && broadbandWake(short)
                val defer = liveContext && noisy && tick+80 < ticks
                if (defer) {
                    delayed = cnn
                    delayedStarts++
                }
                // At EOF there is no additional history. Keep V6 instead of padding.
                if (direct || ((late || (noisy && !defer)) && confirmPair(true))) {""")
    src=replace(src,"require(x.size in 2..52000)", "require(x.size in 2..64800)")
    return replace(src,'" slowCalls=', '" delayedStarts=$delayedStarts delayedChecks=$delayedChecks slowCalls=')


def stage(repo):
    target=(repo/SOURCE).resolve()/"WakeStream.kt"
    if target.is_relative_to(REPO) or target.is_symlink() or target.stat().st_nlink!=1:
        raise ValueError("Expected external study copy")
    original=retry(lead(stream(patch((REPO/SOURCE/target.name).read_text(encoding="utf8")))))
    if target.read_text(encoding="utf8")!=original:
        raise ValueError("Expected exact stage_retry output")
    target.write_text(extend(original),encoding="utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("snapshot",type=Path)
    stage(cli.parse_args().snapshot)
