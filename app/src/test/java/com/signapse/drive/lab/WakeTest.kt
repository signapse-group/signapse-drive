package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe

class WakeTest : StringSpec({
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
    }
})
