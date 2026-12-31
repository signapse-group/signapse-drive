package com.signapse.drive.lab

import java.io.File
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import kotlin.math.*

private val bins = DoubleArray(24) { 2 * cos(2 * PI * (200 + 150 * it) / 16000) }
private val window = DoubleArray(320) { 0.5 - 0.5 * cos(2 * PI * it / 319) }

internal class SpectrumFrame(private val dualGain: Boolean = false) {
    private val weighted = DoubleArray(window.size)
    val energy = DoubleArray(bins.size)
    val quiet = DoubleArray(if (dualGain) bins.size else 0)
    var quietReady = false
        private set

    private fun normalize(values: DoubleArray): Boolean {
        val norm = sqrt(values.sumOf { it*it })
        if (norm < 0.1) return false
        for (k in values.indices) values[k] /= norm
        return true
    }

    fun read(input: FloatArray, start: Int): Boolean {
        for (i in window.indices) weighted[i] = input[start+i] * window[i]
        for (k in bins.indices) {
            var a = 0.0
            var b = 0.0
            for (i in window.indices) {
                val next = weighted[i] + bins[k]*a - b
                b = a
                a = next
            }
            val power = max(0.0, a*a + b*b - bins[k]*a*b)
            energy[k] = ln(1 + power)
            // Apply -10 dB to power before logarithmic compression, sharing the
            // Goertzel calculation. Neither the recording nor the ASR input changes.
            if (dualGain) quiet[k] = ln(1 + 0.1 * power)
        }
        quietReady = dualGain && normalize(quiet)
        return normalize(energy)
    }
}

// Lab-only prefix matching. 20 ms frames with a 10 ms hop.
fun spectrum(input: FloatArray): List<DoubleArray> {
    val frame = SpectrumFrame()
    return (0..input.size - 320 step 160).mapNotNull { start ->
        if (frame.read(input, start)) frame.energy.copyOf() else null
    }
}

// Dynamic time warping with an open end so the command can follow the keyword.
fun prefixDistance(reference: List<DoubleArray>, query: List<DoubleArray>): Double =
    frameDistance(reference, query, true)

// An isolated call must match all the way to the end. Otherwise a rising or
// truncated final vowel can disappear into the unscored suffix of a prefix.
internal fun fullDistance(reference: List<DoubleArray>, query: List<DoubleArray>): Double =
    frameDistance(reference, query, false)

private fun frameDistance(reference: List<DoubleArray>, query: List<DoubleArray>, open: Boolean): Double {
    if (reference.isEmpty() || query.size < reference.size/2) return Double.POSITIVE_INFINITY
    val limit = min(query.size, reference.size*2)
    if (!open && limit != query.size) return Double.POSITIVE_INFINITY
    val minimum = max(1, reference.size/2)
    if (limit < minimum) return Double.POSITIVE_INFINITY
    var previous = DoubleArray(limit+1) { Double.POSITIVE_INFINITY }
    var row = DoubleArray(limit+1)
    previous[0] = 0.0
    for (frame in reference) {
        row[0] = Double.POSITIVE_INFINITY
        for (i in 1..limit) {
            val distance = frame.indices.sumOf { k ->
                val d = frame[k] - query[i-1][k]
                d*d
            }
            row[i] = distance + minOf(previous[i-1], previous[i], row[i-1])
        }
        val scratch = previous
        previous = row
        row = scratch
    }
    if (!open) return previous[limit] * 2 / (reference.size + query.size)
    var best = Double.POSITIVE_INFINITY
    for (i in minimum..limit) best = min(best, previous[i])
    return best / reference.size
}

// Independent synthetic templates. The threshold comes from the earlier Piper
// fixtures, not from the cases being scored. This never opens a microphone.
internal fun wakePrefix(words: List<String>): Boolean = words.take(3) == listOf("trợ", "lý", "ơi")

private const val ISOLATED_LIMIT = .25

internal class IsolatedWake(
    private val matches: List<List<DoubleArray>>, private val alternatives: List<List<DoubleArray>>
) {
    init { require(matches.isNotEmpty() && alternatives.isNotEmpty()) }

    fun distance(input: List<DoubleArray>): Double {
        val best = matches.minOf { fullDistance(it, input) }
        if (best > ISOLATED_LIMIT || alternatives.any { fullDistance(it, input) <= best }) {
            return Double.POSITIVE_INFINITY
        }
        return best
    }
}

// A match on the abbreviated connected template must not authorize a bare call.
// Require the full acoustic template and the same boundary on two ASR alignments.
internal fun verifiedPrefix(first: List<String>, second: List<String>, distance: () -> Double): Boolean {
    if (!wakePrefix(first) || !wakePrefix(second)) return false
    if (first.size == 3 || second.size == 3) {
        return first.size == second.size && distance() in 0.0..ISOLATED_LIMIT
    }
    return true
}

internal fun probeWake(dir: File, verifier: OfflineRecognizer? = null): String = buildString {
    // Development choice: first 40 non-silent frames of the connected Piper fixture.
    val connected = spectrum(pcm(File(dir, "9.wav").readBytes())).take(40)
    require(connected.size == 40)
    var target = emptyList<DoubleArray>()
    var near = emptyList<DoubleArray>()
    val keyword = listOf("trợ", "lý", "ơi")
    forEachClip(File(dir, "eval.zip")) { id, raw, words ->
        val frames = spectrum(raw)
        when (id) {
            0 -> { require(words == keyword && frames.isNotEmpty()); target = frames }
            1 -> { require(words == listOf("trợ", "lý", "mới") && frames.isNotEmpty()); near = frames }
            else -> {
                val score = prefixDistance(target, frames)
                val other = prefixDistance(near, frames)
                val joined = prefixDistance(connected, frames)
                val hit = score <= ISOLATED_LIMIT
                val dual = hit || joined <= 0.16
                // File-based upper bound, not an always-on ASR loop. Never dispatch an action.
                val check = if (verifier != null && dual) transcribe(verifier, raw) else null
                val extra = if (verifier == null) "" else
                    " checked=${check != null} verified=${check != null && wakePrefix(check.words)} cpuUs=${check?.cpuUs ?: 0}"
                appendLine("probeId=${id-2} positive=${wakePrefix(words)} " +
                    "distance=$score near=$other hit=$hit guarded=${hit && score < other} " +
                    "joined=$joined dual=$dual$extra")
            }
        }
    }
}
