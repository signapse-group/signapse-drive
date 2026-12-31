package com.signapse.drive.lab

import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import kotlin.math.*

/** Lab replay only. Return an onset for dual ASR confirmation, never a wake decision. */
internal class HybridWake(file: File) {
    private val student = FloatArray(18363)
    private val teacher: FloatArray?
    private var w = student
    init {
        require(file.length() == 4L * w.size || file.length() == 8L * w.size)
        val raw = file.readBytes()
        val digest = MessageDigest.getInstance("SHA-256").digest(raw).joinToString("") { "%02x".format(it) }
        teacher = when (digest) {
            "42c51899fcf26ace9ad55871933e640cec2be23852caaf156e3ebb6f3e9b5628" -> null
            "c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502" -> FloatArray(w.size)
            else -> error("Unexpected wake network")
        }
        val weights = ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        weights.get(student)
        teacher?.let { weights.get(it) }
    }

    private val hann = FloatArray(512) { (.5 - .5 * cos(2 * PI * it / 511)).toFloat() }
    private val real = DoubleArray(512)
    private val imag = DoubleArray(512)
    private val cosines = DoubleArray(256) { cos(2 * PI * it / 512) }
    private val sines = DoubleArray(256) { -sin(2 * PI * it / 512) }
    private val knots = DoubleArray(26) { 800 * (7700.0/800).pow(it/25.0) - 700 }
    private val mel = Array(225) { i ->
        val f = i * 16000.0 / 512
        FloatArray(24) { j -> max(0.0, min(
            (f-knots[j])/(knots[j+1]-knots[j]),
            (knots[j+2]-f)/(knots[j+2]-knots[j+1]))).toFloat() }
    }
    private val spec = FloatArray(64*24)
    private val scratch = FloatArray(64)
    private val a = FloatArray(64*24)
    private val b = FloatArray(32*20)

    // Reuse 60 out of 64 spectra at each 80 ms hop. Radix-2 FFT in bit-reversed order.
    private fun frame(x: FloatArray, start: Int, at: Int) {
        for (i in real.indices) {
            real[Integer.reverse(i) ushr 23] = (x[start+i]*hann[i]).toDouble()
        }
        imag.fill(0.0)
        var half = 1
        while (half < 512) {
            for (base in 0 until 512 step 2*half) {
                for (i in 0 until half) {
                    val k = i*(256/half)
                    val l = base+i
                    val r = l+half
                    val re = real[r]*cosines[k]-imag[r]*sines[k]
                    val im = real[r]*sines[k]+imag[r]*cosines[k]
                    real[r] = real[l]-re
                    imag[r] = imag[l]-im
                    real[l] += re
                    imag[l] += im
                }
            }
            half *= 2
        }
        spec.fill(0f, at, at+24)
        for (i in 4..224) {
            val power = (real[i]*real[i]+imag[i]*imag[i]).toFloat()
            for (j in 0 until 24) spec[at+j] += power*mel[i][j]
        }
    }

    private var cursor = 48
    private fun layer(input: FloatArray, output: FloatArray, rows: Int, channels: Int,
                      width: Int, stride: Int, residual: Boolean = false) {
        val kernel = if (stride == 0) 1 else 3
        val bias = cursor + kernel*channels*width
        val count = if (stride == 0) 1 else rows/stride
        for (i in 0 until count) {
            val idx = i*width
            w.copyInto(output, idx, bias, bias+width)
            for (j in 0 until kernel) {
                val row = i*stride+j-kernel/2
                if (row !in 0 until rows) continue
                for (k in 0 until channels) {
                    val value = input[row*channels+k]
                    val base = cursor+(j*channels+k)*width
                    for (u in 0 until width) output[idx+u] += value*w[base+u]
                }
            }
            if (residual) for (u in idx until idx+width) output[u] += input[u]
            if (width != 3) for (u in idx until idx+width) output[u] = max(0f, output[u])
        }
        cursor = bias+width
    }

    private fun score(): Double {
        val eps = spec.max()*1e-5f+1e-10f
        for (j in 0 until 24) {
            for (i in 0 until 64) scratch[i] = spec[24*i+j]
            scratch.sort()
            val base = scratch[10]+eps
            for (i in j until a.size step 24) a[i] = ln1p(spec[i]/base)
        }
        for (i in a.indices step 24) {
            var sum = 0f
            for (j in 0 until 24) sum += a[i+j]*a[i+j]
            val norm = max(1f, sqrt(sum/24))
            for (j in 0 until 24) a[i+j] = (a[i+j]/norm-w[j])/w[24+j]
        }
        cursor = 48
        layer(a, b, 64, 24, 20, 2)
        layer(b, a, 32, 20, 20, 1, true)
        layer(a, b, 32, 20, 24, 2)
        layer(b, a, 16, 24, 24, 1, true)
        layer(a, b, 1, 384, 32, 0)
        layer(b, a, 1, 32, 3, 0)
        check(cursor == w.size)
        return 1.0/(1.0+exp((a[1]-a[0]).toDouble())+exp((a[2]-a[0]).toDouble()))
    }

    private val scores = DoubleArray(4)
    private val supported = BooleanArray(4)
    private var epoch = -1
    private var next = 0
    private var pending = -1
    var checks = 0
        private set

    fun reset() {
        next = 0
        epoch = -1
        pending = -1
        scores.fill(0.0)
        supported.fill(false)
        spec.fill(0f)
    }

    private fun peak(x: FloatArray, start: Int, n: Int): Double {
        var high = 0.0
        for (i in 0 until n) {
            var sum = 0.0
            val at = start+1600*i
            for (k in at until at+1600) sum += x[k]*x[k]
            high = max(high, sum)
        }
        return high
    }

    // Ring mirrors two halves, current tick written to both at offset and offset+half.
    fun advance(ring: FloatArray, offset: Int, tick: Int): Int {
        require(ring.size >= 2*325*160)
        if (epoch < 0) epoch = tick
        val end = offset+ring.size/2+160
        val start = tick+1-130
        if (start >= epoch && start % 8 == 0) {
            val first = if (start < epoch+8) 0 else 60
            if (first > 0) spec.copyInto(spec, 0, 4*24)
            for (i in first until 64) frame(ring, end-130*160+i*320, 24*i)
            scores.copyInto(scores, 0, 1)
            // Keep the teacher's peak and refractory period intact. The adapted
            // network can veto a proposal but cannot move the ASR window.
            w = teacher ?: student
            scores[3] = score()
            supported.copyInto(supported, 0, 1)
            supported[3] = teacher == null || (scores[3] >= .97 && run {
                w = student
                score() >= .97
            })
            if (pending < 0 && scores[0] >= .97) {
                var best = 0
                for (i in 1..3) if (scores[i] > scores[best]) best = i
                val onset = start-24+8*best+30
                if (onset >= next && max(0, onset-150) >= epoch) {
                    next = onset+100
                    val at = end-(tick+1-onset)*160
                    val n = min(14, onset/10-1)
                    if (scores[1] >= .97 && peak(ring, at-(n+1)*1600, n)*5 < peak(ring, at, 10)) {
                        if (supported[0] && supported[1]) pending = onset
                        next = onset+175
                    }
                }
            }
        }
        if (pending < 0 || tick+1 != pending+175) return -1
        val result = pending
        pending = -1
        checks++
        return result
    }
}
