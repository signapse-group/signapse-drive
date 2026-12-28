package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe
import io.kotest.assertions.throwables.shouldThrow
import java.nio.ByteBuffer
import java.nio.ByteOrder

class ScoreTest : StringSpec({
    "synthetic cases retain the destination and polarity" {
        listOf("MỞ  BẢN ĐỒ!", "Dừng nhạc.", "Bài tiếp theo", "mở nhạc",
            "chỉ đường đến Hà Nội", "đừng mở nhạc", "hôm nay trời đẹp")
            .map(::classify) shouldBe expected
    }
    "ambiguous or incomplete instructions are rejected" {
        listOf("", "mở nhạc và dừng nhạc", "chỉ đường đến", "chỉ đường đến Hà Nam",
            "không mở bản đồ", "https://example.org").forEach {
            classify(it) shouldBe Action.REJECT
        }
    }
    "canonical PCM16 only" {
        val wav = ByteBuffer.allocate(46).order(ByteOrder.LITTLE_ENDIAN)
            .put("RIFF".toByteArray()).putInt(38).put("WAVEfmt ".toByteArray())
            .putInt(16).putInt(65537).putInt(16000).putInt(32000)
            .putShort(2).putShort(16).put("data".toByteArray()).putInt(2)
            .putShort(Short.MIN_VALUE).array()
        pcm(wav).single() shouldBe -1f
        for (i in listOf(0, 4, 8, 12, 16, 20, 22, 24, 28, 32, 34, 36, 40)) {
            val bad = wav.clone()
            bad[i] = (bad[i]+1).toByte()
            shouldThrow<IllegalArgumentException> { pcm(bad) }
        }
        shouldThrow<IllegalArgumentException> { pcm(wav.copyOf(45)) }
    }
})
