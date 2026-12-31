"""Require the first ASR token to coincide with the dual-CNN proposal."""
from pathlib import Path
import argparse
from stage_memory import change,REPO,SOURCE


def stage(root):
    root=root.resolve()
    if root.name!="snapshot" or root.is_relative_to(REPO):
        raise ValueError("Expected an external study")
    change(root/SOURCE/"AudioProbe.kt",[
        ("data class Decode(val words: List<String>, val cpuUs: Long)",
         "data class Decode(val words: List<String>, val cpuUs: Long, val firstTime: Float? = null)"),
        ("val text = try {","val result = try {"),
        ("recognizer.getResult(stream).text","recognizer.getResult(stream)"),
        ("return Decode(normalizedWords(text), us)",
         "return Decode(normalizedWords(result.text), us, result.timestamps.firstOrNull())")])
    change(root/SOURCE/"WakeStream.kt",[
        ("var temporalHits = 0","""var temporalHits = 0
    var checkedTimes = 0
    var lateTokens = 0
    var noTime = 0"""),
        ("                fun confirmPair(slow: Boolean): Boolean {","""                // Use the actual length of leading audio, even at stream start.
                // Allow 600 ms after the CNN onset for the first emitted token.
                // Never move a proposal to a different time or change scoring.
                fun coincides(decoded: Decode, slow: Boolean): Boolean {
                    val raw = decoded.firstTime
                    if (raw == null || !raw.isFinite() || raw < 0f) {
                        noTime++
                        return false
                    }
                    checkedTimes++
                    val at = if (slow) raw * .95f else raw
                    val leadIn = minOf(cnn,150) / 100f
                    if (at <= leadIn + .6f) return true
                    lateTokens++
                    return false
                }
                fun confirmPair(slow: Boolean): Boolean {"""),
        ("if (!wakePrefix(first.words)) return false","if (!wakePrefix(first.words) || !coincides(first,slow)) return false"),
        ("return wakePrefix(second.words)","return wakePrefix(second.words) && coincides(second,slow)"),
        ('" rumbleSamples=', '" checkedTimes=${checkedTimes} lateTokens=${lateTokens} noTime=${noTime} rumbleSamples=')])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("snapshot",type=Path)
    stage(cli.parse_args().snapshot)
