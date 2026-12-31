package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.assertions.throwables.shouldThrow
import io.kotest.matchers.shouldBe

class WakeTest : StringSpec({
    "wake proposals tolerate timing drift without relaxing score or accepting invalid input" {
        val x = FloatArray(22000)
        proposeWake(x, 2000) { _, i -> if (i == 3280) .98 else .1 } shouldBe true
        proposeWake(x, 0) { _, i -> require(i >= 0); .979 } shouldBe false
        proposeWake(x, -1) { _, _ -> 1.0 } shouldBe false
    }
    "onset detection keeps all VAD samples across a ring wrap and asks ASR twice" {
        val ring = FloatArray(2*260*160)
        var blocks = 0
        val gate = WakeOnset({ frame ->
            frame.first() shouldBe (blocks*512+1).toFloat()
            frame.last() shouldBe ((blocks+1)*512).toFloat()
            blocks += 1
            blocks >= 101
        }, {}, { context, start ->
            context[start] shouldBe (101*512-3424+1).toFloat()
            (context.size - start >= 15440) shouldBe true
            .99
        })
        val hits = mutableListOf<Int>()
        for (tick in 0 until 480) {
            val offset = tick%260*160
            for (i in 0..159) {
                ring[offset+i] = (tick*160+i+1).toFloat()
                ring[offset+i+260*160] = ring[offset+i]
            }
            val at = gate.advance(ring, offset, tick)
            if (at >= 0) hits.add(at)
        }
        blocks shouldBe 150
        gate.evaluated shouldBe 1
        hits shouldBe listOf((101*512-3424)/160)
        val words = normalizedWords("trợ lý ơi mở bản đồ")
        checkCall(words, false, true, true) shouldBe WakeDecision.WAIT
        checkCall(words, false, false, true) shouldBe WakeDecision.IGNORE
        checkCall(words, true, false, true) shouldBe WakeDecision.ACCEPT
        checkCall(words.drop(1), true, false, true) shouldBe WakeDecision.IGNORE
    }

    "muting discards a pending speech onset and non-finite scores never trigger" {
        var speaking = true
        val gate = WakeOnset({ speaking }, { speaking = false }, { _, _ -> Double.NaN })
        val ring = FloatArray(2*260*160)
        fun play(range: IntRange) {
            for (tick in range) gate.advance(ring, tick%260*160, tick) shouldBe -1
        }
        play(0..34)
        gate.reset()
        play(100..220)
        gate.evaluated shouldBe 0
        speaking = true
        play(221..350)
        gate.evaluated shouldBe 1
    }

    "a detection in the wrong four-second window cannot cover a missed wake" {
        val labels = byteArrayOf(1, 0, 1, 0)
        scoreWakeSlots(labels, setOf(0, 1)) shouldBe (2 to 1)
        scoreWakeSlots(labels, setOf(0, 2)) shouldBe (2 to 2)
        scoreWakeSlots(ByteArray(4), setOf(2)) shouldBe (0 to 0)
        shouldThrow<IllegalArgumentException> { scoreWakeSlots(labels, setOf(4)) }
        shouldThrow<IllegalArgumentException> { scoreWakeSlots(byteArrayOf(2), emptySet()) }
    }

    "both DTW gains share the same signal and quiet frames cannot reuse an earlier score" {
        val x = FloatArray(320) { (kotlin.math.sin(it * .18) + .5*kotlin.math.sin(it * .45)).toFloat() }
        val frame = SpectrumFrame(dualGain = true)
        frame.read(x, 0) shouldBe true
        frame.quietReady shouldBe true
        val control = SpectrumFrame()
        control.read(x, 0) shouldBe true
        control.energy.contentEquals(frame.energy) shouldBe true
        control.quietReady shouldBe false
        control.read(FloatArray(320) { x[it]*kotlin.math.sqrt(.1f) }, 0) shouldBe true
        for (i in frame.energy.indices) {
            (kotlin.math.abs(control.energy[i] - frame.quiet[i]) < 1e-5) shouldBe true
        }
        frame.read(FloatArray(320), 0) shouldBe false
        frame.quietReady shouldBe false
    }
    "an ongoing phrase is filtered before the expensive decoder, independently of volume" {
        val onset = 9600
        val x = FloatArray(onset + 3200) { .2f }
        strongLeadIn(x, onset) shouldBe true
        strongLeadIn(x, onset - 160) shouldBe false
        strongLeadIn(x, x.size - 1599) shouldBe false
        // A loud burst in the safety margin does not count as earlier speech.
        x.fill(0f, 0, 8000)
        x.fill(1f, 8000, 9600)
        strongLeadIn(x, onset) shouldBe false
        x.fill(.125f, 0, 8000)
        x.fill(.25f, onset)
        strongLeadIn(x, onset) shouldBe true
        x.fill(.5f, onset + 1600)
        strongLeadIn(x, onset) shouldBe false
        strongLeadIn(FloatArray(x.size) { x[it] * .25f }, onset) shouldBe false
    }
    "a provisional call never wakes at EOF or after a contradictory final syllable" {
        val bare = normalizedWords("trợ lý ơi")
        val joined = normalizedWords("trợ lý ơi bài trước")
        val near = normalizedWords("trợ lý ới")
        checkCall(bare, false, true) shouldBe WakeDecision.WAIT
        checkCall(bare, false, false) shouldBe WakeDecision.IGNORE
        checkCall(near, false, true) shouldBe WakeDecision.IGNORE
        checkCall(near, true, true) shouldBe WakeDecision.IGNORE
        checkCall(bare, true, false) shouldBe WakeDecision.ACCEPT
        checkCall(joined, false, true) shouldBe WakeDecision.ACCEPT
        checkCall(joined, true, true) shouldBe WakeDecision.ACCEPT
        MORE_TICKS shouldBe 20
    }
    "assistant playback mutes the detector and discards partial matches" {
        val gate = PlaybackGate()
        gate.muted(0, false) shouldBe false
        gate.muted(1, true) shouldBe true
        gate.muted(50, true) shouldBe true
        gate.muted(75, false) shouldBe true
        gate.muted(76, false) shouldBe false
        val path = WakePath(listOf(doubleArrayOf(0.0), doubleArrayOf(1.0)), 0.01)
        path.advance(doubleArrayOf(0.0), 1)
        path.reset()
        path.advance(doubleArrayOf(1.0), 2) shouldBe -1
    }
    "stream search finds an unaligned keyword and forgets partial matches across silence" {
        val a = doubleArrayOf(1.0, 0.0)
        val b = doubleArrayOf(0.0, 1.0)
        val path = WakePath(listOf(a,b,a,b), 0.01)
        path.advance(b, 7) shouldBe -1
        path.advance(a, 8) shouldBe -1
        path.advance(b, 9) shouldBe -1
        path.advance(a, 10) shouldBe -1
        path.advance(b, 11) shouldBe 8
        path.advance(a, 20) shouldBe -1
        path.advance(b, 21)
        path.advance(a, 40) shouldBe -1
        path.advance(b, 41) shouldBe -1
    }
    "verification requires the complete accented prefix" {
        for (text in listOf("Trợ lý ơi!", "trợ lý ơi mở nhạc")) {
            wakePrefix(normalizedWords(text)) shouldBe true
        }
        for (text in listOf("", "trợ lý", "trợ lý ới", "trợ lý ư", "trợ lý mới", "trợ lý à",
                "gọi trợ lý ơi", "tro ly oi", "đừng gọi trợ lý ơi")) {
            wakePrefix(normalizedWords(text)) shouldBe false
        }
    }
    "bare calls require both complete decodes and the isolated template" {
        val bare = normalizedWords("trợ lý ơi")
        val joined = normalizedWords("trợ lý ơi mở bản đồ")
        val near = normalizedWords("trợ lý ới")
        verifiedPrefix(bare, bare) { .25 } shouldBe true
        for (bad in listOf(.26, Double.NaN, Double.POSITIVE_INFINITY, -.1)) {
            verifiedPrefix(bare, bare) { bad } shouldBe false
        }
        for (other in listOf(joined, near, emptyList())) {
            verifiedPrefix(bare, other) { error("Inconsistent boundary") } shouldBe false
            verifiedPrefix(other, bare) { error("Inconsistent boundary") } shouldBe false
        }
        verifiedPrefix(joined, joined) { error("Not a bare call") } shouldBe true
    }
    "a nearby isolated vowel and a tied distance both veto a call" {
        val a = doubleArrayOf(0.0)
        val b = doubleArrayOf(.4)
        val call = listOf(a, a, a)
        val rival = listOf(a, a, b)
        val detector = IsolatedWake(listOf(call), listOf(rival))
        detector.distance(call) shouldBe 0.0
        detector.distance(rival) shouldBe Double.POSITIVE_INFINITY
        detector.distance(listOf(a, a, doubleArrayOf(.2))) shouldBe Double.POSITIVE_INFINITY
        detector.distance(emptyList()) shouldBe Double.POSITIVE_INFINITY
        prefixDistance(call, rival) shouldBe 0.0
        (fullDistance(call, rival) > 0.0) shouldBe true
        fullDistance(call, call + call + a) shouldBe Double.POSITIVE_INFINITY
    }
    "prefix test tolerates repeated frames and a following command" {
        val a = doubleArrayOf(1.0, 0.0)
        val b = doubleArrayOf(0.0, 1.0)
        val ref = listOf(a, b, a)
        prefixDistance(ref, listOf(a, a, b, a, b)) shouldBe 0.0
        (prefixDistance(ref, listOf(a, a, a)) > 0.0) shouldBe true
    }
    "silence cannot match" {
        val silence = spectrum(FloatArray(16000))
        prefixDistance(silence, silence) shouldBe Double.POSITIVE_INFINITY
        prefixDistance(listOf(doubleArrayOf(1.0)), emptyList()) shouldBe Double.POSITIVE_INFINITY
    }
    "spectral check requires enrolled bands, not just a loud burst" {
        fun tone(hz: Int) = FloatArray(11200) { kotlin.math.sin(2*Math.PI*hz*it/16000).toFloat() }
        val a = tone(450)
        val b = tone(750)
        val gate = WakeBandGate(a, b)
        gate.allows(FloatArray(2400) + a, 2400) shouldBe true
        gate.allows(FloatArray(b.size) { b[it]*.1f }, 0) shouldBe true
        gate.allows(tone(3200), 0) shouldBe false
        gate.allows(FloatArray(8000), 0) shouldBe false
        gate.allows(a, -1) shouldBe false
        gate.allows(floatArrayOf(.1f), 0) shouldBe false
    }
    "rolling rows keep the open end and the first column boundary" {
        val a = doubleArrayOf(0.0)
        val b = doubleArrayOf(1.0)
        prefixDistance(listOf(a,b,a,b), listOf(b,a,b,b,a)) shouldBe 0.25
        prefixDistance(listOf(a,b), listOf(b,b)) shouldBe 0.5
        val signal = FloatArray(1600) { kotlin.math.sin(it * 0.2).toFloat() }
        val frames = spectrum(signal)
        frames.size shouldBe 9
        prefixDistance(frames, spectrum(signal)) shouldBe 0.0
    }
})
