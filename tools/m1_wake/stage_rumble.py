"""Causal low-frequency interference control, opt-in for isolated ONSET streams."""
import argparse
from pathlib import Path
from stage_context import REPO, SOURCE, patch, stream, lead, retry, extend, replace


FILTER="""
// Two causal one-pole high-pass sections (120 Hz at 16 kHz).
// Activate only on sustained low frequency energy in past 500 ms windows.
// Fade over 20 ms. Hold through the next five seconds of speech.
internal class RumbleFilter {
    private var low1 = 0.0
    private var low2 = 0.0
    private var power = 0.0
    private var smooth = 0.0
    private var sum = 0.0
    private var samples = 0
    private var remaining = 0
    private var blend = 0
    var activeSamples = 0
        private set
    var detections = 0
        private set

    fun reset() {
        low1 = 0.0
        low2 = 0.0
        power = 0.0
        smooth = 0.0
        sum = 0.0
        samples = 0
        remaining = 0
        blend = 0
    }

    fun accept(x: Float): Float {
        val value = x.toDouble()
        low1 += .04603 * (value - low1)
        val first = value - low1
        low2 += .04603 * (first - low2)
        if (remaining > 0) {
            blend = minOf(320, blend + 1)
            remaining--
        } else if (blend > 0) blend--
        sum += value
        power += value * value
        samples++
        if (samples % 80 == 0) {
            // Energy of the mean over each 5 ms interval.
            smooth += sum * sum / 80
            sum = 0.0
        }
        if (samples == 8000) {
            if (power > 8000 * 1e-6 && smooth >= .8 * power) {
                remaining = 80000
                detections++
            }
            samples = 0
            power = 0.0
            smooth = 0.0
        }
        if (blend == 0) return x
        activeSamples++
        return (value - (low1 + low2) * (blend / 320.0)).coerceIn(-1.0, 1.0).toFloat()
    }
}
"""


def filtered(src):
    src=replace(src,"val gate = PlaybackGate()","val gate = PlaybackGate()\n    val rumble = RumbleFilter()")
    src=replace(src,"temporal?.reset()","temporal?.reset()\n                    rumble.reset()")
    line="val value = ((bytes[2*i].toInt() and 255) or (bytes[2*i+1].toInt() shl 8)) / 32768f"
    src=replace(src,line,line.replace("= ","= rumble.accept(")+")")
    return replace(src,'" delayedStarts=', '" rumbleSamples=$'+'{rumble.activeSamples} rumbleWindows=$'+'{rumble.detections} delayedStarts=')+FILTER


def isolate(src):
    # CNN and DTW retain their training signal. Only the VAD path and
    # its full verification history receive the conditioned signal.
    src=replace(src,"val ring = FloatArray(half * 2)",
                "val ring = FloatArray(half * 2)\n    val speechRing = FloatArray(half * 2)")
    src=replace(src,"                    ring.fill(0f)",
                "                    ring.fill(0f)\n                    speechRing.fill(0f)")
    original="((bytes[2*i].toInt() and 255) or (bytes[2*i+1].toInt() shl 8)) / 32768f"
    src=replace(src,"val value = rumble.accept("+original+")",f"""val value = {original}
                val conditioned = rumble.accept(value)
                speechRing[offset+i] = conditioned
                speechRing[offset+i+half] = conditioned""")
    src=replace(src,"onsetGate?.advance(ring, offset, tick)","onsetGate?.advance(speechRing, offset, tick)")
    src=replace(src,"val audio = ring.copyOfRange(end - count*160, end)",
                "val audio = (if (fromOnset) speechRing else ring).copyOfRange(end - count*160, end)")
    return replace(src,'" rumbleSamples=', '" isolatedOnset=1 rumbleSamples=')


def sustained(src):
    # Three of the past four half-second windows must indicate rumble.
    # Isolated mechanical sounds should not switch the whole front end.
    src=replace(src,"    private var remaining = 0","    private var recent = 0\n    private var remaining = 0")
    src=replace(src,"        remaining = 0\n        blend = 0","        remaining = 0\n        recent = 0\n        blend = 0")
    src=replace(src,"            if (power > 8000 * 1e-6 && smooth >= .8 * power) {",
                """            val vote = if (power > 8000 * 1e-6 && smooth >= .8 * power) 1 else 0
            recent = ((recent shl 1) or vote) and 15
            if (recent.countOneBits() >= 3) {""")
    return replace(src,'" rumbleSamples=', '" sustained=1 rumbleSamples=')


def stage(root,isolated=False,stable=False):
    root=root.resolve()
    target=root/SOURCE/"WakeStream.kt"
    if root.name!="snapshot" or root.is_relative_to(REPO) or target.resolve()!=target or target.stat().st_nlink!=1:
        raise ValueError("Use private snapshot")
    src=extend(retry(lead(stream(patch((REPO/SOURCE/target.name).read_text(encoding="utf8"))))))
    if target.read_text(encoding="utf8")!=src:
        raise ValueError("Run after stage_context")
    body=filtered(src)
    if stable and isolated:
        raise ValueError("Choose a single experiment")
    target.write_text(isolate(body) if isolated else sustained(body) if stable else body,encoding="utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("snapshot",type=Path)
    cli.add_argument("--isolated",action="store_true")
    cli.add_argument("--stable",action="store_true")
    args=cli.parse_args()
    stage(args.snapshot,args.isolated,args.stable)
