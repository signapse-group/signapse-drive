"""Optional V7 snapshot-only music confirmation by short full-waveform resampling."""
from pathlib import Path
from stage_rival import ROOT,SRC
import argparse

HELPER="""
// Restrict to a complete exact phrase from the original pass. Do not replace
// any token, reopen a mandatory confirmation, or resolve a competing verb.
internal fun tempoIndex(first: List<String>, second: List<String>): Int? {
    val index = when (first) {
        listOf("mở", "nhạc") -> 0
        listOf("tắt", "nhạc") -> 1
        else -> return null
    }
    if (second.size != 2 || second == first || second.any { it.isEmpty() }) return null
    val forbidden = setOf("dừng", "tạm", "ngừng", "bỏ", "sai", "khoan", "trợ", "lý", "ơi",
        "giảm", "thêm", "chỉ", "dẫn", "đi", "đưa", "tìm")
    if (second.any { it !in first && (it in blockers || it in competingWords ||
                it in otherMusic || it in forbidden) }) return null
    val uncertainNoun = second[0] == first[0] && second[1].startsWith("nh")
    val uncertainVerb = second[1] == first[1] && second[0] != first[1] && second[0][0] != first[0][0]
    return if (uncertainNoun || uncertainVerb) index else null
}

// Uniform sampling, preserving both endpoints. Silence padding follows the
// original first pass. No VAD trim, gain changes, hints, or original overwrite.
internal fun tempoView(raw: FloatArray, percent: Int): FloatArray {
    require(percent == 95 || percent == 105)
    require(raw.size in 2..80000)
    val count = maxOf(2, (raw.size*percent + 50)/100)
    val pad = if (raw.size <= 32000) 1600 else 0
    val samples = FloatArray(pad+count)
    for (i in 0 until count) {
        val t = i.toDouble()*raw.lastIndex/(count-1)
        val left = t.toInt()
        val right = minOf(left+1, raw.lastIndex)
        val a = raw[left].toDouble()
        samples[pad+i] = (a + (t-left)*(raw[right].toDouble()-a)).toFloat()
    }
    return samples
}
"""
TRIAL="""
                // Pre-intent check for a disputed music pair only. Keep all
                // downstream verification, including the original acoustic veto.
                if (profile == Profile.BACKGROUND && route == Route.FILE && !joined &&
                    raw.size in 2..80000 && skippedSamples == 0 && !decoded.confirm &&
                    !pauseConfirmed && !recovered && !recoveryChecked && checkedPair &&
                    disagreement && views != null && views.size == 2 && first == words &&
                    primary != null && alternate != null) {
                    val index = tempoIndex(first, views[1])
                    if (index != null) {
                        val measured = System.nanoTime()
                        val direct = primary.support(raw, index)
                        val mixed = alternate.support(raw, index)
                        acousticUs += (System.nanoTime() - measured) / 1000
                        if (direct in .8..1.0 && mixed in .8..1.0) {
                            tempoChecked = true
                            fun agrees(percent: Int): Boolean {
                                val samples = tempoView(raw, percent)
                                return try { verification(samples) == first }
                                finally { samples.fill(0f) }
                            }
                            if (agrees(95) && agrees(105)) {
                                tempoSupported = true
                                // APPLY_OPT_IN
                            }
                        }
                    }
                }
"""
APPLY="""tempoApplied = true
                                disagreement = false"""


def stage(folder,apply=False):
    folder=folder.resolve()
    if folder.name!="snapshot" or folder.is_relative_to(ROOT):
        raise ValueError("Need an external snapshot")
    changes={}
    for name,replacements in (
        ("Evaluation.kt",[("private val ambiguousPause",HELPER+"\nprivate val ambiguousPause")]),
        ("Pipeline.kt",[
            ("    var recoveryChecked = false","""    var tempoChecked = false
    var tempoSupported = false
    var tempoApplied = false
    var recoveryChecked = false"""),
            ("                if (joined) {",TRIAL.replace("// APPLY_OPT_IN",APPLY if apply else "// Observe only.")+"                if (joined) {"),
            ('"recoveryChecked=${replay.recoveryChecked} ', '''"tempoChecked=${replay.tempoChecked} tempoSupported=${replay.tempoSupported} tempoApplied=${replay.tempoApplied} " +
                "recoveryChecked=${replay.recoveryChecked} '''),
        ]),
    ):
        path=folder/SRC/name
        if path.resolve()!=path or path.stat().st_nlink!=1:
            raise ValueError("Separate source copy required")
        text=path.read_text(encoding="utf-8")
        if "tempoIndex" in text or (name=="Pipeline.kt" and "recoveryApplied = true" not in text):
            raise ValueError("Stage once after stage_recovery.py --apply-music")
        for old,new in replacements:
            if text.count(old)!=1:
                raise ValueError(f"Upstream changes in {name}")
            text=text.replace(old,new)
        changes[path]=text
    for path,text in changes.items():
        path.write_text(text,encoding="utf-8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("--apply-music",action="store_true")
    args=cli.parse_args()
    stage(args.folder,args.apply_music)
