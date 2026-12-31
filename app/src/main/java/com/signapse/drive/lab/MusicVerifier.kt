package com.signapse.drive.lab

import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.sqrt

/** Local development weights. The verifier can only withhold an ASR candidate, never create one. */
internal class MusicVerifier private constructor(private val params: FloatArray) {
    companion object {
        private const val WIDTH = 25
        private const val INPUT = 48 * WIDTH
        private const val HIDDEN = 48
        internal const val SIZE = (INPUT*2 + INPUT*HIDDEN + HIDDEN + HIDDEN*3 + 3) * 4

        fun read(file: File): MusicVerifier {
            require(file.length() == SIZE.toLong())
            val data = FloatArray(SIZE/4)
            ByteBuffer.wrap(file.readBytes()).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().get(data)
            require(data.all { it.isFinite() })
            return MusicVerifier(data)
        }

        // Select exactly one verifier from the raw signal, before any ASR.
        // The lower quartile of 20 ms powers must be within 10 dB of mean
        // power. Require 500 ms of audio. This is not a music detector.
        internal fun raisedFloor(raw: FloatArray): Boolean {
            if (raw.size !in 8000..192000) return false
            val blocks = DoubleArray(raw.size / 320)
            var total = 0.0
            for (i in blocks.indices) {
                var power = 0.0
                for (k in i*320 until (i+1)*320) {
                    val s = raw[k].toDouble()
                    power += s*s
                }
                blocks[i] = power
                total += power
            }
            if (!total.isFinite() || total <= 0.0) return false
            blocks.sort()
            return 5 * blocks[blocks.size/4] * blocks.size >= total
        }

        // Matched to tools/music_verifier.py. Sample 32 positions across the phrase and
        // another 16 near the end to check its final syllable. No frame is removed from ASR.
        internal fun features(raw: FloatArray): FloatArray? {
            if (raw.size !in 320..192000) return null
            val peak = raw.maxOf { abs(it) }
            if (!peak.isFinite() || peak < 1e-5f) return null
            val samples = FloatArray(raw.size) { raw[it] * (.6f / peak) }
            val levels = DoubleArray(1 + (raw.size - 320)/160) { i ->
                var sum = 0.0
                for (k in i*160 until i*160+320) {
                    val x = samples[k].toDouble()
                    sum += x*x
                }
                sqrt(sum / 320)
            }
            val top = levels.maxOrNull() ?: return null
            if (top < 1e-9) return null
            for (i in levels.indices) levels[i] /= top
            val threshold = (levels.sortedArray()[levels.size/10] * 2.5).coerceIn(.12, .3)
            val first = maxOf(0, levels.indexOfFirst { it >= threshold } - 3)
            val last = minOf(levels.lastIndex, levels.indexOfLast { it >= threshold } + 3)
            val result = FloatArray(INPUT)
            val frame = SpectrumFrame()
            for (i in 0 until 48) {
                val at = if (i < 32) first + (i*(last-first)+15)/31 else maxOf(first, last-(47-i)*2)
                if (frame.read(samples, at*160)) {
                    for (k in frame.energy.indices) result[i*WIDTH+k] = frame.energy[k].toFloat()
                }
                result[i*WIDTH+24] = levels[at].toFloat()
            }
            samples.fill(0f)
            return result
        }
    }

    fun support(raw: FloatArray, expected: Int): Double {
        require(expected == 0 || expected == 1)
        val x = features(raw) ?: return 0.0
        val b = INPUT*2 + INPUT*HIDDEN
        val hidden = params.copyOfRange(b, b+HIDDEN)
        var at = INPUT*2
        for (i in x.indices) {
            val z = (x[i] - params[i]) * params[INPUT+i]
            for (j in hidden.indices) hidden[j] += z * params[at++]
        }
        at = b + HIDDEN
        val logits = DoubleArray(3) { params[params.size-3+it].toDouble() }
        for (value in hidden) {
            for (j in logits.indices) logits[j] += maxOf(0f, value) * params[at++]
        }
        val max = logits.max()
        return exp(logits[expected]-max) / logits.sumOf { exp(it-max) }
    }
}

// The verifier scores particular acoustic classes, not all paraphrases of an intent.
// Class order is shared with the trainer. A mismatch can only withhold support.
private val acousticClasses by lazy {
    requireNotNull(MusicVerifier::class.java.getResourceAsStream("/music-verifier.classes"))
        .bufferedReader().useLines { rows -> rows.map(::normalizedWords).toList() }
}
internal fun acousticCoverage(index: Int, words: List<String>) = acousticClasses.getOrNull(index) == words
