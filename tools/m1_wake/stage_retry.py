"""Private snapshot only. One slower replay of broadband, dual-CNN candidates."""
import argparse
from pathlib import Path
from stage_aligned import SOURCE, REPO, patch, stream, replace
from stage_lead import lead

HELPERS = """
// Check for sustained high-frequency interference in the first ASR view.
// Second differences of independent samples have six times their variance.
private fun broadbandWake(x: FloatArray): Boolean {
    if (x.size < 24000) return false
    var total = 0.0
    val power = DoubleArray(75)
    for (frame in power.indices) {
        val first = x.size - 24000 + 320 * frame
        var value = 0.0
        for (j in first until first+320) {
            val v = x[j].toDouble()
            total += v*v
            if (j >= first+2) {
                val diff = v - 2.0*x[j-1] + x[j-2]
                value += diff*diff
            }
        }
        power[frame] = value / (318*6)
    }
    power.sort()
    return total > 0 && power[15] > .006 * total / 24000
}

// Fixed 19:20 resampling. Keep both the lead-in and the keyword in each view.
private fun slowWake(x: FloatArray): FloatArray {
    require(x.size in 2..52000)
    return FloatArray(((x.size-1)*20 + 18)/19) { i ->
        val at = i*19/20
        val rem = i*19 % 20
        (((20-rem) * x[at].toDouble() + rem * x[at+1]) / 20).toFloat()
    }
}
"""


def retry(source):
    source = replace(source, "    var temporalHits = 0", """    var temporalHits = 0
    var slowCalls = 0
    var slowHits = 0""")
    source = replace(source, '" duplicateSkips=', '" slowCalls=$slowCalls slowHits=$slowHits duplicateSkips=')
    start = source.index("                val first = transcribe(asr, ring.copyOfRange(begin, end - 3200))")
    end = source.index("                activeMaxKiB = ", start)
    changed = """                val short = ring.copyOfRange(begin, end - 3200)
                expiresAt = maxOf(expiresAt, tick + keepSeconds*100)
                fun confirmPair(slow: Boolean): Boolean {
                    val first = transcribe(asr, if (slow) slowWake(short) else short)
                    if (slow) slowCalls++
                    asrUs += first.cpuUs
                    if (!wakePrefix(first.words)) return false
                    extensions++
                    rechecks++
                    val full = ring.copyOfRange(begin, end)
                    val second = transcribe(asr, if (slow) slowWake(full) else full)
                    if (slow) slowCalls++
                    asrUs += second.cpuUs
                    return wakePrefix(second.words)
                }
                val direct = confirmPair(false)
                if (direct || (broadbandWake(short) && confirmPair(true))) {
                    if (!direct) slowHits++
                    verified++
                    temporalHits++
                    lastWake = cnn
                    hitSlots.add(cnn / 400)
                    if (playback?.get(cnn / 400 * 400) == 1.toByte()) playbackHits++
                    expiresAt = maxOf(expiresAt, tick + maxOf(60, keepSeconds)*100)
                }
"""
    return source[:start] + changed + source[end:] + HELPERS


def stage(repo):
    target = (repo/SOURCE).resolve()/"WakeStream.kt"
    if target.is_relative_to(REPO) or target.is_symlink() or target.stat().st_nlink != 1:
        raise ValueError("Expected external study snapshot")
    original = lead(stream(patch((REPO/SOURCE/target.name).read_text(encoding="utf8"))))
    if target.read_text(encoding="utf8") != original:
        raise ValueError("Expected exact stage_lead output")
    target.write_text(retry(original),encoding="utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("snapshot",type=Path)
    stage(cli.parse_args().snapshot)

