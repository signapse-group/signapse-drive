"""Cross-check CNN and actual Silero edges on the same monotonic sample clock."""
from pathlib import Path
import argparse
from stage_memory import change,REPO,SOURCE


def stage(root):
    root=root.resolve()
    if root.name!="snapshot" or root.is_relative_to(REPO):
        raise ValueError("External snapshot only")
    change(root/SOURCE/"WakeOnset.kt",[
        ("    private var active = false","""    private var active = false
    // At most one rising edge per two 32 ms frames. Keep more than
    // 3 seconds, including an extended retry and 300 ms of pre-roll.
    private val edges = IntArray(64) { -10000 }
    private var index = 0

    fun laterSpeech(proposal: Int): Boolean {
        var late = false
        for (edge in edges) {
            val delta = edge - proposal
            if (delta in -30..30) return false
            if (delta in 31..100) late = true
        }
        // Silence from VAD alone is not a veto for low-volume speech.
        return late
    }"""),
        ("        resetVad()", "        resetVad()\n        edges.fill(-10000)\n        index = 0"),
        ("                if (detected && !active && pending < 0) {","""                if (detected && !active) {
                    edges[index] = maxOf(epoch, first+i-2*frame.size-2400) / 160
                    index = (index+1) % edges.size
                }
                if (detected && !active && pending < 0) {""")])
    change(root/SOURCE/"WakeStream.kt",[
        ("val rumble = RumbleFilter()", """val rumble = RumbleFilter()
    var laterSpeechSkips = 0"""),
        ("            if (cnn >= lastWake + 200 && cnn >= 0) {","""            // A distinct rising edge later in the CNN's first second
            // contradicts its onset. Keep the independent VAD path alive.
            if (cnn >= lastWake + 200 && cnn >= 0 && onsetGate?.laterSpeech(cnn) == true) {
                laterSpeechSkips++
            } else if (cnn >= lastWake + 200 && cnn >= 0) {"""),
        ('" rumbleSamples=', '" laterSpeechSkips=${laterSpeechSkips} rumbleSamples=')])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("snapshot",type=Path)
    stage(cli.parse_args().snapshot)
