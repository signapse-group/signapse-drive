package com.signapse.drive.lab

import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.ln1p
import kotlin.math.sqrt

/** A candidate at the first speech onset, always followed by the ordinary ASR checks. */
internal class WakePrefixModel private constructor(private val weights: FloatArray) {
    companion object {
        const val SIZE = 53300
        private const val ROWS = 64
        private const val FEATURES = 25
        private const val HOP = 240
        private const val WIDTH = 320
        private val hann = DoubleArray(WIDTH) { .5 - .5 * cos(2 * PI * it / (WIDTH - 1)) }
        private val factors = DoubleArray(96) { 2 * cos(2 * PI * (it + 3) / WIDTH) }

        fun read(file: File): WakePrefixModel {
            require(file.length() == SIZE.toLong())
            val params = FloatArray(SIZE/4)
            ByteBuffer.wrap(file.readBytes()).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().get(params)
            require(params.all { it.isFinite() })
            return WakePrefixModel(params)
        }

        // Mirror train_wake_prefix.py on PCM16. Use the first 965 ms starting
        // 40 ms before the VAD onset. Only this classifier receives the crop.
        internal fun features(raw: FloatArray, onset: Int): FloatArray? {
            if (onset !in raw.indices || onset > raw.size - WIDTH) return null
            val start = maxOf(0, onset - 640)
            val end = minOf(raw.size, start + (ROWS-1)*HOP + WIDTH)
            if (end - start < WIDTH) return null
            var peak = 0.0
            for (i in start until end) peak = maxOf(peak, abs(raw[i].toDouble()))
            if (!peak.isFinite() || peak < 1e-5) return null
            val x = DoubleArray(WIDTH)
            val energy = DoubleArray(ROWS)
            val bands = Array(24) { DoubleArray(ROWS) }
            for (i in 0 until ROWS) {
                val offset = start + i*HOP
                if (offset >= end) break
                var total = 0.0
                for (j in x.indices) {
                    val sample = if (offset+j < end) raw[offset+j]*(.6/peak) else 0.0
                    total += sample*sample
                    x[j] = sample*hann[j]
                }
                energy[i] = sqrt(total / WIDTH)
                for (j in factors.indices) {
                    var a = 0.0
                    var b = 0.0
                    val f = factors[j]
                    for (v in x) {
                        val next = v + f*a - b
                        b = a
                        a = next
                    }
                    bands[j/4][i] += maxOf(0.0, a*a + b*b - f*a*b)
                }
            }
            val level = maxOf(1e-9, energy.max())
            val out = FloatArray(ROWS * FEATURES)
            for (band in bands) {
                val floor = band.sortedArray()[12]
                for (i in band.indices) band[i] = ln1p(band[i]/(.02 + floor))
            }
            for (i in 0 until ROWS) {
                val norm = maxOf(1.0, sqrt(bands.sumOf { it[i]*it[i] }))
                for (j in bands.indices) out[i*FEATURES+j] = (bands[j][i]/norm).toFloat()
                out[i*FEATURES+24] = (energy[i]/level).toFloat()
            }
            return out
        }
    }

    fun score(raw: FloatArray, onset: Int): Double {
        val x = features(raw, onset) ?: return 0.0
        for (i in x.indices) {
            val j = i % FEATURES
            x[i] = (x[i] - weights[j]) * weights[FEATURES+j]
        }
        var offset = 2*FEATURES
        // All layers store row-major kernels followed by biases. The first
        // two use width-three convolution, ReLU, and adjacent-pair max pooling.
        fun layer(input: FloatArray, width: Int, outputs: Int, stride: Int = 0): FloatArray {
            val bias = offset + width*outputs
            val pooled = stride != 0
            val rows = if (pooled) (input.size/stride - 2)/2 else 1
            val result = FloatArray(rows*outputs)
            for (row in 0 until rows) {
                for (part in 0..(if (pooled) 1 else 0)) {
                    val start = (2*row+part)*stride
                    for (j in 0 until outputs) {
                        var sum = weights[bias+j]
                        for (k in 0 until width) sum += input[start+k]*weights[offset+k*outputs+j]
                        val index = row*outputs+j
                        result[index] = if (outputs == 3) sum else maxOf(sum, result[index])
                    }
                }
            }
            offset = bias + outputs
            return result
        }
        val first = layer(x, 3*FEATURES, 16, FEATURES)
        val second = layer(first, 3*16, 24, 16)
        val hidden = layer(second, second.size, 32)
        val logits = layer(hidden, hidden.size, 3)
        check(offset == weights.size)
        val peak = logits.max().toDouble()
        return exp(logits[0]-peak) / logits.sumOf { exp(it-peak) }
    }
}
