package com.signapse.drive.lab

import kotlin.math.*

// Lab-only prefix matching. Compare a synthetic reference to a different speaking rate.
// 20 ms frames, 10 ms hop. Remove silent edges before comparing spectral shape.
fun spectrum(input: FloatArray): List<DoubleArray> {
    val bins = DoubleArray(24) { 2 * cos(2 * PI * (200 + 150 * it) / 16000) }
    val window = DoubleArray(320) { 0.5 - 0.5 * cos(2 * PI * it / 319) }
    val frames = (0..input.size - 320 step 160).map { start ->
        val energy = DoubleArray(bins.size) { k ->
            var a = 0.0
            var b = 0.0
            for (i in window.indices) {
                val next = window[i] * input[start+i] + bins[k]*a - b
                b = a
                a = next
            }
            ln(1 + max(0.0, a*a + b*b - bins[k]*a*b))
        }
        val norm = sqrt(energy.sumOf { it*it })
        if (norm < 0.1) null else DoubleArray(bins.size) { energy[it]/norm }
    }
    return frames.filterNotNull()
}

// Dynamic time warping with an open end so the command can follow the keyword.
fun prefixDistance(reference: List<DoubleArray>, query: List<DoubleArray>): Double {
    if (reference.isEmpty() || query.size < reference.size/2) return Double.POSITIVE_INFINITY
    val limit = min(query.size, reference.size*2)
    var previous = DoubleArray(limit+1) { Double.POSITIVE_INFINITY }
    previous[0] = 0.0
    for (frame in reference) {
        val row = DoubleArray(limit+1) { Double.POSITIVE_INFINITY }
        for (i in 1..limit) {
            val distance = frame.indices.sumOf { k ->
                val d = frame[k] - query[i-1][k]
                d*d
            }
            row[i] = distance + minOf(previous[i-1], previous[i], row[i-1])
        }
        previous = row
    }
    return previous.drop(max(1, reference.size/2)).min() / reference.size
}
