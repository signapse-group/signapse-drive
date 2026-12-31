package com.signapse.drive.lab

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sqrt

/**
 * Lab-only check after a coarse DTW match, before creating an ASR session.
 * Uses only the two enrollment waveforms. This can veto, never authorize, a wake.
 */
internal class WakeBandGate(first: FloatArray, joined: FloatArray) {
    private companion object {
        const val FRAMES = 36
        const val BANDS = 58
        const val LIMIT = .30
        val hann = DoubleArray(320) { .5 - .5 * cos(2 * PI * it / 319) }
        val factors = DoubleArray(2*BANDS) { 2 * cos(2 * PI * (it + 4) / 320) }
    }

    private val window = DoubleArray(320)
    private val templates = listOf(enroll(first), enroll(joined))

    // Adjacent pairs of DFT bins from 200 to 5950 Hz. Mean centering avoids
    // treating broadband energy as evidence for the shape of a syllable.
    private fun read(samples: FloatArray, at: Int, output: DoubleArray) {
        for (i in window.indices) window[i] = samples[at+i]*hann[i]
        var total = 0.0
        for (j in output.indices) {
            var power = 0.0
            for (k in 2*j..2*j+1) {
                val f = factors[k]
                var a = 0.0
                var b = 0.0
                for (x in window) {
                    val next = x + f*a - b
                    b = a
                    a = next
                }
                power += maxOf(0.0, a*a + b*b - f*a*b)
            }
            output[j] = sqrt(power)
            total += output[j]
        }
        var norm = 0.0
        for (i in output.indices) {
            output[i] -= total/BANDS
            norm += output[i]*output[i]
        }
        val scale = 1.0 / maxOf(sqrt(norm), 1e-10)
        for (j in output.indices) output[j] *= scale
    }

    private fun enroll(samples: FloatArray): List<DoubleArray> {
        val active = SpectrumFrame()
        val ref = ArrayList<DoubleArray>(FRAMES)
        for (at in 0..samples.size-320 step 160) {
            if (!active.read(samples, at)) continue
            ref.add(DoubleArray(BANDS).also { read(samples, at, it) })
            if (ref.size == FRAMES) break
        }
        require(ref.size == FRAMES)
        return ref
    }

    fun allows(samples: FloatArray, onset: Int): Boolean {
        if (onset !in samples.indices) return false
        val columns = Array(templates.size) { DoubleArray(FRAMES+1) { Double.POSITIVE_INFINITY } }
        val input = DoubleArray(BANDS)
        // Both ends of the query are free. Every reference frame must be scored.
        for (at in maxOf(0, onset - 14*160)..samples.size-320 step 160) {
            read(samples, at, input)
            for (k in templates.indices) {
                val costs = columns[k]
                var diagonal = 0.0
                costs[0] = 0.0
                for (i in 1..FRAMES) {
                    val v = templates[k][i-1]
                    var dot = 0.0
                    for (j in input.indices) dot += v[j]*input[j]
                    val best = minOf(diagonal, costs[i-1], costs[i])
                    diagonal = costs[i]
                    costs[i] = best + maxOf(0.0, 2 - 2*dot)
                }
                if (costs.last() <= LIMIT * FRAMES) return true
            }
        }
        return false
    }
}
