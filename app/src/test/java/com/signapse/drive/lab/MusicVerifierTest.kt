package com.signapse.drive.lab

import com.signapse.drive.intent.Decision as IntentDecision
import io.kotest.assertions.throwables.shouldThrow
import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.ln
import kotlin.math.sin

class MusicVerifierTest : StringSpec({
    "the primary score can only veto a weak background match" {
        corroborateMusic(.3, true) { .1 } shouldBe 0.0
        corroborateMusic(.3, true) { .99 } shouldBe .3
        for (s in listOf(.1, .8)) corroborateMusic(s, true) { error("not weak") } shouldBe s
        corroborateMusic(.3, false) { error("not background") } shouldBe .3
    }
    val tone = FloatArray(6400) {
        if (it in 1600 until 4800) sin(it*2*PI*500/16000).toFloat() else 0f
    }
    "feature sampling and spectrum agree with the CPU implementation on a gated tone" {
        val x = requireNotNull(MusicVerifier.features(tone))
        x.size shouldBe 1200
        (abs(x[4*25+2] - .739566) < .0001) shouldBe true
        (abs(x[4*25+24] - .707107) < .0001) shouldBe true
        for (i in listOf(16, 44)) (x[i*25+2] > .999) shouldBe true
        for (i in listOf(0, 2, 30, 31, 32, 35, 47)) x[i*25+24] shouldBe 0f
        MusicVerifier.features(FloatArray(6400)) shouldBe null
    }
    "the binary reader checks length, finite values and row order" {
        val file = File.createTempFile("acoustic", ".f32")
        try {
            shouldThrow<IllegalArgumentException> { MusicVerifier.read(file) }
            val bytes = ByteBuffer.allocate(MusicVerifier.SIZE).order(ByteOrder.LITTLE_ENDIAN)
            bytes.putFloat(MusicVerifier.SIZE-12, ln(2.0).toFloat())
            file.writeBytes(bytes.array())
            val verifier = MusicVerifier.read(file)
            (abs(verifier.support(tone, 0) - .5) < .00001) shouldBe true
            (abs(verifier.support(tone, 1) - .25) < .00001) shouldBe true
            verifier.support(FloatArray(320), 0) shouldBe 0.0
            file.writeBytes(bytes.putFloat(0, Float.NaN).array())
            shouldThrow<IllegalArgumentException> { MusicVerifier.read(file) }
        } finally { file.delete() }
    }
    "select one guard using only the floor of a complete signal" {
        MusicVerifier.raisedFloor(FloatArray(8000)) shouldBe false
        MusicVerifier.raisedFloor(FloatArray(7999) { .1f }) shouldBe false
        MusicVerifier.raisedFloor(FloatArray(8000) { .1f }) shouldBe true
        MusicVerifier.raisedFloor(FloatArray(16000) { if (it < 8000) .01f else .5f }) shouldBe false
        MusicVerifier.raisedFloor(FloatArray(16000) { if (it < 8000) .2f else .5f }) shouldBe true
        MusicVerifier.raisedFloor(FloatArray(8000) { Float.NaN }) shouldBe false
        Profile.BACKGROUND.repeats shouldBe true
        Profile.BACKGROUND.compact shouldBe true
        Profile.BACKGROUND.stable shouldBe true
    }
    "a music score cannot create an action, replace a label or undo a veto" {
        val open = IntentDecision("PLAY_MUSIC", null, "candidate")
        val block = IntentDecision(null, null, "unsupported")
        val words = normalizedWords("mở nhạc")
        checkMusic(words, block) { error("Vetoed") } shouldBe block
        checkMusic(words, open) { null }.label shouldBe null
        checkMusic(words, open) { .199 }.reason shouldBe "acoustic_veto"
        checkMusic(words, open) { .799 }.reason shouldBe "acoustic_uncertain"
        checkMusic(words, open) { it shouldBe 0; .8 } shouldBe open
        checkMusic(normalizedWords("tắt nhạc"), IntentDecision("PAUSE", null, "candidate")) {
            it shouldBe 1
            0.99
        }.label shouldBe "PAUSE"
        checkMusic(words, open) { Double.NaN }.label shouldBe null
    }
    "alternate play and pause verbs cannot bypass or borrow an acoustic class" {
        val open = IntentDecision("PLAY_MUSIC", null, "candidate")
        val pause = IntentDecision("PAUSE", null, "candidate")
        for (text in listOf("phát nhạc", "nghe nhạc", "bật nhạc", "dừng nhạc", "dừng lại")) {
            for (decision in listOf(open, pause)) {
                checkMusic(normalizedWords(text), decision) { error("No matching class") }
                    .reason shouldBe "acoustic_uncertain"
            }
        }
        checkMusic(normalizedWords("mở nhạc"), pause) { error("Wrong label") }.label shouldBe null
        checkMusic(normalizedWords("tắt nhạc"), open) { error("Wrong label") }.label shouldBe null
        val next = IntentDecision("NEXT", null, "candidate")
        checkMusic(normalizedWords("bài tiếp"), next) { error("Unrelated intent") } shouldBe next
    }
})
