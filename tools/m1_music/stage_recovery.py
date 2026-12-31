"""Optional isolated FILE replay. Default instrumentation never changes a verdict."""
import argparse
from pathlib import Path
from stage_rival import ROOT, SRC

CHECK = """
// No hints or word substitutions. The initial verb must not name a rival,
// cancel a request, or be an expression for which confirmation is required.
internal fun recoveryMusicIndex(first: List<String>, second: List<String>): Int? {
    val index = when (second) {
        listOf("mở", "nhạc") -> 0
        listOf("tắt", "nhạc") -> 1
        else -> return null
    }
    if (first.size != 2 || first.last() != second.last()) return null
    val verb = first[0]
    if (verb.isEmpty() || verb[0] == second[0][0] ||
        verb in blockers || verb in competingWords || verb in otherMusic ||
        verb in setOf("dừng", "tạm", "ngừng", "bỏ", "sai", "khoan", "trợ", "lý", "ơi",
                      "giảm", "thêm", "chỉ", "dẫn", "đi", "đưa", "tìm")) return null
    return index
}
"""

TRIAL = """
                // Full waveform only, before any Intent decision. Never alter a
                // slot, a multi-verb command, an acoustic veto or a confirmation.
                if (route == Route.FILE && profile == Profile.BACKGROUND && !joined &&
                    raw.size <= 32000 && !decoded.confirm && !pauseConfirmed && !recovered &&
                    checkedPair && disagreement && views != null && views.size == 2 &&
                    primary != null && alternate != null) {
                    val candidateWords = views[1]
                    val classIndex = recoveryMusicIndex(first, candidateWords)
                    if (classIndex != null) {
                        val measured = System.nanoTime()
                        val mainScore = primary.support(raw, classIndex)
                        val bedScore = alternate.support(raw, classIndex)
                        acousticUs += (System.nanoTime() - measured) / 1000
                        if (mainScore in .8..1.0 && bedScore in .8..1.0) {
                            recoveryChecked = true
                            if (aligned(520) == candidateWords && aligned(840) == candidateWords) {
                                recoverySupported = true
                                // APPLY_OPT_IN
                            }
                        }
                    }
                }
"""
APPLY = """words = candidateWords
                                disagreement = false
                                recoveryApplied = true"""


def stage(folder, apply=False):
    folder = folder.resolve()
    if folder.name!="snapshot" or folder.is_relative_to(ROOT):
        raise ValueError("Need external snapshot")
    pending = {}
    for name, replacements in (
        ("Evaluation.kt", [("private val ambiguousPause",CHECK+"\nprivate val ambiguousPause")]),
        ("Pipeline.kt", [
            ("    var nluUs = 0L", """    var differentHead = false
    var differentTail = false
    var nluUs = 0L"""),
            ('            val gated = checkMusic', '''            // Diagnostic only. No words or slot values leave the process.
            if (disagreement && views != null && views.size >= 2) {
                differentHead = views[0].firstOrNull() != views[1].firstOrNull()
                differentTail = views[0].drop(1) != views[1].drop(1)
            }
            val gated = checkMusic'''),
            ("    var pauseRetry = false", """    var recoveryChecked = false
    var recoverySupported = false
    var recoveryApplied = false
    var pauseRetry = false"""),
            ("                if (joined) {", TRIAL.replace("// APPLY_OPT_IN",APPLY if apply else "// Shadow only.")+"                if (joined) {"),
            ('"pauseRetry=${replay.pauseRetry} ', '''"differentHead=${replay.differentHead} differentTail=${replay.differentTail} " +
                "recoveryChecked=${replay.recoveryChecked} recoverySupported=${replay.recoverySupported} " +
                "recoveryApplied=${replay.recoveryApplied} pauseRetry=${replay.pauseRetry} '''),
        ]),
    ):
        path=folder/SRC/name
        if path.resolve()!=path or path.stat().st_nlink!=1:
            raise ValueError("Isolated source copy required")
        text=path.read_text(encoding="utf-8")
        if "recoveryMusicIndex" in text:
            raise ValueError("Already staged")
        for old,new in replacements:
            if text.count(old)!=1:
                raise ValueError(f"Check upstream changes to {name}")
            text=text.replace(old,new)
        pending[path]=text
    for path,text in pending.items():
        path.write_text(text,encoding="utf-8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("--apply-music",action="store_true",help="Lab file replay only after negative screening")
    args=cli.parse_args()
    stage(args.folder,args.apply_music)
