package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe

class TriggerGateTest : StringSpec({
    "disabled Drive or muted mic blocks queued start and live delivery" {
        for (source in listOf(null, Trigger.WAKE, Trigger.KEY, Trigger.TOUCH)) {
            liveInputAllowed(source, enabled = false, wheel = true, muted = false) shouldBe false
            liveInputAllowed(source, enabled = true, wheel = true, muted = true) shouldBe false
        }
    }
    "turning off the wheel during recognition vetoes only the key command" {
        liveInputAllowed(Trigger.KEY, true, true, false) shouldBe true
        liveInputAllowed(Trigger.KEY, true, false, false) shouldBe false
        liveInputAllowed(Trigger.TOUCH, true, false, false) shouldBe true
        liveInputAllowed(Trigger.WAKE, true, false, false) shouldBe true
    }
    "never play TTS over the detector or repeat a stale result on resume" {
        allowSpeech(true, true, true) shouldBe false
        allowSpeech(false, true, false) shouldBe false
        allowSpeech(false, false, true) shouldBe false
        allowSpeech(false, true, true) shouldBe true
    }
    "only assistant keys, no media or volume keys" {
        assistantKey(android.view.KeyEvent.KEYCODE_ASSIST) shouldBe true
        assistantKey(android.view.KeyEvent.KEYCODE_VOICE_ASSIST) shouldBe true
        for (code in listOf(24, 25, 79, 85, 86, 87, 88, 126, 127)) assistantKey(code) shouldBe false
    }
    "30 distinct keys, one turn each despite repeat and simultaneous wake" {
        val gate = TriggerGate()
        repeat(30) {
            val time = 1000L * it
            gate.request(Trigger.KEY, time) shouldBe Effect.START
            gate.request(Trigger.WAKE, time + 1) shouldBe Effect.IGNORE
            gate.request(Trigger.KEY, time + 350, 1) shouldBe Effect.IGNORE
            gate.request(Trigger.KEY, time + 400) shouldBe Effect.IGNORE
            gate.end()
        }
    }
    "touch cancels after the debounce window, late wake cannot take over" {
        val gate = TriggerGate()
        gate.request(Trigger.WAKE, 1) shouldBe Effect.START
        gate.request(Trigger.TOUCH, 300) shouldBe Effect.IGNORE
        gate.request(Trigger.TOUCH, 301) shouldBe Effect.CANCEL
        gate.owner shouldBe null
        gate.request(Trigger.WAKE, 302) shouldBe Effect.IGNORE
    }
    "a sample blocks other sources" {
        val gate = TriggerGate()
        gate.request(Trigger.SAMPLE, 0) shouldBe Effect.START
        gate.request(Trigger.KEY, 400) shouldBe Effect.IGNORE
        gate.request(Trigger.WAKE, 500) shouldBe Effect.IGNORE
    }
    "wake needs both checks plus a bare prefix before a split" {
        val call = listOf("trợ", "lý", "ơi")
        val packet = WakePacket(FloatArray(50000), 0, 20000, 24000)
        val answers = ArrayDeque<List<String>>()
        val fake = object : ChainDecoder {
            override fun first(raw: FloatArray, profile: Profile): String = error("unexpected")
            override fun unhinted(samples: FloatArray) = answers.removeFirst()
        }
        answers.addAll(listOf(call, emptyList()))
        packet.verified(fake) shouldBe false
        answers.addAll(listOf(call, call, call + "đừng"))
        packet.verified(fake) shouldBe false
        answers.addAll(listOf(call, call, call))
        packet.verified(fake) shouldBe true
    }
})
