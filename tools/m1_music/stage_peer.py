"""Lab-only peer verifier before checkMusic. No change to Evidence or Intent."""
import argparse
from pathlib import Path
from stage_rival import ROOT,SRC

SOURCE = """
            // Work only on the original approved two-word candidate. Both original
            // ASR views must agree. Never revisit a denied, ambiguous or required prompt.
            val peerIndex = when (heard) {
                listOf("mở", "nhạc") -> if (checked.label == "PLAY_MUSIC") 0 else null
                listOf("tắt", "nhạc") -> if (checked.label == "PAUSE") 1 else null
                else -> null
            }
            var peerResult: Double? = null
            if (peerIndex != null && profile == Profile.BACKGROUND && route == Route.FILE &&
                !joined && checkedPair && !disagreement && checked.reason == "candidate" &&
                checked.parameter == null && state == SpeechState.READY && !pauseConfirmed &&
                !recovered && !recoveryChecked && !tempoChecked && views != null &&
                views.size == 2 && views.all { it == heard } && raw.size in 320..80000 &&
                primary != null && alternate != null) {
                val initial = support(peerIndex)
                if (initial != null && initial >= .2 && initial < .8) {
                    peerChecked = true
                    val peer = if (elevatedFloor) primary else alternate
                    fun measurePeer(samples: FloatArray): Double {
                        val tick = System.nanoTime()
                        val s = peer.support(samples, peerIndex)
                        acousticUs += (System.nanoTime() - tick) / 1000
                        return s
                    }
                    val direct = measurePeer(raw)
                    if (direct in .8..1.0) {
                        val lead = if (raw.size <= 32000) 1600 else 0
                        val fast = tempoView(raw, 95)
                        val slow = tempoView(raw, 105)
                        fun shifted(input: FloatArray): Double {
                            if (lead == 0) return measurePeer(input)
                            val body = input.copyOfRange(lead, input.size)
                            return try { measurePeer(body) } finally { body.fill(0f) }
                        }
                        try {
                            val a = shifted(fast)
                            val b = shifted(slow)
                            if (a in .8..1.0 && b in .8..1.0) {
                                peerStable = true
                                // The first ASR may have skipped a quiet tail. Require
                                // the full original and the two complete rate variants.
                                if ((skippedSamples == 0 || aligned(lead/16) == heard) &&
                                    verification(fast) == heard && verification(slow) == heard) {
                                    peerSupported = true
                                    // APPLY_OPT_IN
                                }
                            }
                        } finally {
                            fast.fill(0f)
                            slow.fill(0f)
                        }
                    }
                }
            }
            val gated = checkMusic(heard, checked) { index ->
                if (index == peerIndex) peerResult ?: support(index) else support(index)
            }"""
APPLY = """peerResult = minOf(direct, a, b)
                                    peerApplied = true"""


def stage(folder,apply=False):
    folder=folder.resolve()
    if folder.name!="snapshot" or folder.is_relative_to(ROOT):
        raise ValueError("Need external snapshot")
    path=folder/SRC/"Pipeline.kt"
    if path.resolve()!=path or path.stat().st_nlink!=1:
        raise ValueError("Independent source copy required")
    text=path.read_text(encoding="utf-8")
    if "peerChecked" in text or "tempoApplied = true" not in text:
        raise ValueError("Stage once after stage_tempo.py --apply-music")
    for old,new in (
        ("    var tempoChecked = false", """    var peerChecked = false
    var peerStable = false
    var peerSupported = false
    var peerApplied = false
    var tempoChecked = false"""),
        ("            val gated = checkMusic(heard, checked, ::support)",
         SOURCE.replace("// APPLY_OPT_IN",APPLY if apply else "// Shadow only.")),
        ('"tempoChecked=${replay.tempoChecked} ','''"peerChecked=${replay.peerChecked} peerStable=${replay.peerStable} " +
                "peerSupported=${replay.peerSupported} peerApplied=${replay.peerApplied} " +
                "tempoChecked=${replay.tempoChecked} '''),
    ):
        if text.count(old)!=1:
            raise ValueError("Unexpected source")
        text=text.replace(old,new)
    path.write_text(text,encoding="utf-8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("--apply-music",action="store_true")
    args=cli.parse_args()
    stage(args.folder,args.apply_music)
