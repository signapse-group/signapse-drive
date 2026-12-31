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
    "explicit playback stops require the entire affirmative phrase" {
        for (command in listOf("dừng phát nhạc", "ngừng phát nhạc", "tạm dừng nhạc", "tắt nhạc")) {
            classify(command) shouldBe Action.STOP
            classify("đừng $command") shouldBe Action.REJECT
            classify("không $command") shouldBe Action.REJECT
            classify("$command rồi mở bản đồ") shouldBe Action.REJECT
        }
        for (fragment in listOf("tạm dừng", "dừng phát", "rừng nhạc", "dùng nhạc")) {
            classify(fragment) shouldBe Action.REJECT
        }
    }
    "homophones and hint-only matches require clarification instead of automatic playback" {
        for (text in listOf("DỪNG nhạc!", "dừng nhạc")) {
            val result = decide(text, Profile.GUARDED)
            result.confirm shouldBe true
            result.action shouldBe Action.REJECT
        }
        for (text in listOf("mở nhạc", "tắt nhạc", "dừng nhạc")) {
            val result = decide(text, Profile.GUARDED, hinted = true)
            result.confirm shouldBe true
            result.action shouldBe Action.REJECT
        }
        decide("tắt nhạc", Profile.GUARDED).action shouldBe Action.STOP
        decide("mở nhạc", Profile.GUARDED).action shouldBe Action.MUSIC
        for (text in listOf("rừng nhạc", "đừng nhạc", "không tắt nhạc", "mở cửa", "tắt tivi")) {
            decide(text, Profile.GUARDED).action shouldBe Action.REJECT
            decide(text, Profile.GUARDED).confirm shouldBe false
        }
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
