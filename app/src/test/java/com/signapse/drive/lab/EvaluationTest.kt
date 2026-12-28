package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe

class EvaluationTest : StringSpec({
    "word distance counts insertions deletions and substitutions" {
        val ref = normalizedWords("ĐỪNG mở nhạc!")
        edits(ref, normalizedWords("mở nhạc")) shouldBe 1
        edits(ref, normalizedWords("đừng mở bản đồ")) shouldBe 2
        edits(ref, emptyList()) shouldBe 3
        edits(emptyList(), ref) shouldBe 3
        edits(ref, normalizedWords("Đừng... MỞ  NHẠC")) shouldBe 0
    }
    "canonical accents remain significant" {
        normalizedWords("hà") shouldBe normalizedWords("Hà")
        edits(normalizedWords("nhạc"), normalizedWords("nhạt")) shouldBe 1
    }
    "padding only affects short utterances without dropping any audio" {
        val short = FloatArray(32000) { 1f }
        Profile.BASE.prepare(short).size shouldBe 32000
        val padded = Profile.PAD.prepare(short)
        padded.size shouldBe 35200
        padded.take(3200).all { it == 0f } shouldBe true
        padded.drop(3200).all { it == 1f } shouldBe true
        Profile.BEAM.prepare(FloatArray(32001)).size shouldBe 32001
    }
    "no broad command aliases when negation can be dropped" {
        classify("mở âm nhạc") shouldBe Action.REJECT
        classify("đừng mở nhạc") shouldBe Action.REJECT
        classify("nhạc") shouldBe Action.REJECT
    }
})
