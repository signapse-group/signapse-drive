"""Lab only. Permit a veto of an ASR disagreement prompt, never an action."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SRC = Path("app/src/main/java/com/signapse/drive/lab")
ELIGIBLE = """
// Limited to the two short, immediately eligible music phrases. An alternative
// music verb or missing token could require confirmation, so retain that prompt.
internal fun rivalVetoIndex(first: List<String>, second: List<String>): Int? {
    val index = when (first) {
        listOf("mở", "nhạc") -> 0
        listOf("tắt", "nhạc") -> 1
        else -> return null
    }
    if (second.any { it != first[0] && (it in otherMusic || it in setOf("dừng", "ngừng", "tạm")) }) return null
    return if (second.any { it in blockers || it in competingWords }) index else null
}
"""
GATE = """
            // No reclassification of an accepted, ambiguous or mandatory prompt.
            // Avoid counting the extra measurements in NLU time.
            if (profile == Profile.BACKGROUND && route == Route.FILE &&
                checked.reason == "disagreement" && checkedPair && disagreement &&
                !joined && !recovered && primary != null && alternate != null &&
                views != null && views.size >= 2 && heard == views[0]) {
                val index = rivalVetoIndex(heard, views[1])
                if (index != null) {
                    val measured = System.nanoTime()
                    val mainScore = primary.support(raw, index)
                    val bedScore = alternate.support(raw, index)
                    acousticUs += (System.nanoTime() - measured) / 1000
                    if (mainScore >= 0.0 && mainScore < .2 && bedScore >= 0.0 && bedScore < .2) {
                        acousticVeto = true
                        rivalVeto = true
                        return@resolve com.signapse.drive.intent.Decision(null, null, "acoustic_veto")
                    }
                }
            }
"""


def stage(folder):
    folder = folder.resolve()
    if folder.name != "snapshot" or folder.is_relative_to(ROOT):
        raise ValueError("Need an external Lab snapshot")
    src = folder / SRC
    changes = {}
    for name, old, new in (
        ("Evaluation.kt", "// An uncertain short utterance", ELIGIBLE+"\n// An uncertain short utterance"),
        ("Pipeline.kt", "            val gated = checkMusic", GATE+"            val gated = checkMusic"),
    ):
        path = src/name
        if path.resolve() != path or path.stat().st_nlink != 1:
            raise ValueError("Separate copy required")
        text = path.read_text(encoding="utf-8")
        if text.count(old)!=1 or "rivalVetoIndex" in text:
            raise ValueError("Unexpected or already staged source")
        if name == "Pipeline.kt":
            for marker, replacement in (
                ("var acousticVeto = false", "var acousticVeto = false\n    var rivalVeto = false"),
                ('acousticVeto=${replay.acousticVeto} ', 'acousticVeto=${replay.acousticVeto} rivalVeto=${replay.rivalVeto} '),
            ):
                if text.count(marker) != 1:
                    raise ValueError("Unexpected reporting format")
                text = text.replace(marker, replacement)
        changes[path]=text.replace(old,new)
    for path, body in changes.items():
        path.write_text(body, encoding="utf-8")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
