package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe

class FinalGateTest : StringSpec({
    val next = Verdict(Outcome.ACCEPT, "NEXT")
    "one final per turn, two independent turns" {
        repeat(2) {
            val gate = FinalGate { true }
            gate.claim(next) shouldBe true
            gate.claim(next) shouldBe false
        }
    }
    "cancelled, expired or replaced before dispatch" {
        var current = true
        val gate = FinalGate { current }
        current = false
        gate.claim(next) shouldBe false
    }
    "never promote invalid finals" {
        val blocked = Outcome.entries.filter { it != Outcome.ACCEPT }.map { Verdict(it, "NEXT") } +
            listOf("OPEN_APP", "NAVIGATE", "SEARCH_PLACE", "SEARCH_MUSIC", "UNKNOWN").map {
                Verdict(Outcome.ACCEPT, it, " ")
            }
        for (verdict in blocked) {
            val gate = FinalGate { true }
            gate.claim(verdict) shouldBe false
            gate.claim(next) shouldBe false
        }
    }
})
