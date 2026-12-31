"""Stage the research extension in a clean, external copy only."""
import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = Path("app/src/main/java/com/signapse/drive/lab")


def patch(source):
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Unexpected WakeStream source: " + old)
        source = source.replace(old, new)

    replace("val capacity = 260", """val capacity = 330
    val temporal = if (onsetGate != null) HybridWake(File(file.parentFile, "temporal.f32")) else null
    var lastWake = -10000
    var temporalHits = 0
    var temporalAsr = 0""")
    replace("onsetGate?.reset()", "onsetGate?.reset()\n                    temporal?.reset()")
    # Preserve R's original clipping and extension limits even with our larger ring.
    replace("coerceAtMost(capacity)", "coerceAtMost(260)")
    replace("count + MORE_TICKS <= capacity", "count + MORE_TICKS <= 260")
    load_start = source.index("                val asr = recognizer ?: run {")
    load_end = source.index("                val check = transcribe", load_start)
    loader = source[load_start:load_end]
    replace(loader, "                val asr = getAsr()\n")
    replace("    fun scan(", loader.replace("                val asr =", "    fun getAsr(): OfflineRecognizer =") + "    fun scan(")
    replace("            val proposed = onsetGate", """            // Run R unchanged. Share only the lazy recognizer, its TTL, and accepted-onset cooldown.
            val cnn = temporal?.advance(ring, offset, tick) ?: -1
            if (cnn >= lastWake + 200 && cnn >= 0) {
                val end = offset + half + 160
                val begin = end - minOf(tick+1, 325)*160
                val asr = getAsr()
                temporalAsr++
                candidates++
                val first = transcribe(asr, ring.copyOfRange(begin, end - 3200))
                asrUs += first.cpuUs
                expiresAt = maxOf(expiresAt, tick + keepSeconds*100)
                if (wakePrefix(first.words)) {
                    extensions++
                    rechecks++
                    val second = transcribe(asr, ring.copyOfRange(begin, end))
                    asrUs += second.cpuUs
                    if (wakePrefix(second.words)) {
                        verified++
                        temporalHits++
                        lastWake = cnn
                        hitSlots.add(cnn / 400)
                        if (playback?.get(cnn / 400 * 400) == 1.toByte()) playbackHits++
                        expiresAt = maxOf(expiresAt, tick + maxOf(60, keepSeconds)*100)
                    }
                }
                activeMaxKiB = maxOf(activeMaxKiB, Debug.getPss())
            }
            val proposed = onsetGate""")
    replace("if (decision == WakeDecision.ACCEPT) {", """if (decision == WakeDecision.ACCEPT && start >= lastWake + 200) {
                    lastWake = start""")
    replace('" onsetCandidates=', '" temporalAsr=$temporalAsr temporalHits=$temporalHits" +\n        " onsetCandidates=')
    return source


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("copy", type=Path)
    folder = (parser.parse_args().copy/SOURCE).resolve()
    target = folder/"WakeStream.kt"
    if folder.is_relative_to(REPO) or target.is_symlink() or target.stat().st_nlink != 1:
        parser.error("Need a separate source copy")
    original = (REPO/SOURCE/target.name).read_text(encoding="utf8")
    if target.read_text(encoding="utf8") != original:
        parser.error("Refuse to overwrite modified WakeStream.kt")
    staged = patch(original)
    with (folder/"HybridWake.kt").open("xb") as out:
        out.write((HERE/"HybridWake.kt").read_bytes())
    target.write_text(staged, encoding="utf8")
