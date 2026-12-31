package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe

class MicGuardTest : StringSpec({
    "readiness needs an identified route, unmuted recorder and live samples" {
        val guard = MicGuard(0)
        guard.frame(32, null, false, true) shouldBe true
        guard.frame(64, 1, null, true) shouldBe true
        guard.frame(96, 1, false, false) shouldBe true
        guard.listening shouldBe false
        guard.frame(128, 1, false, true) shouldBe true
        guard.listening shouldBe true
        for (i in 1..11) guard.frame(128L + i * 500, 1, false, true) shouldBe true
        guard.noSpeechTimeout(5627) shouldBe false
        guard.noSpeechTimeout(5628) shouldBe true
    }
    "stalled input, digital silence and missing route have independent limits" {
        MicGuard(0).valid(800) shouldBe false
        val silent = MicGuard(0)
        silent.frame(500, 1, false, false) shouldBe true
        silent.frame(1000, 1, false, false) shouldBe true
        silent.valid(1499) shouldBe true
        silent.valid(1500) shouldBe false
        val unknown = MicGuard(0)
        for (i in 1..4) unknown.frame(i * 500L, null, false, true) shouldBe true
        unknown.frame(2500, 1, false, true) shouldBe false
    }
    "reject interrupted sessions and keep the next turn independent" {
        fun live() = MicGuard(0).apply { frame(32, 1, false, true) shouldBe true }
        live().frame(64, 1, true, true) shouldBe false
        live().frame(64, 1, null, true) shouldBe false
        live().frame(64, 2, false, true) shouldBe false
        live().frame(64, null, false, true) shouldBe false
        live().frame(64, 1, false, false) shouldBe true
    }
})
