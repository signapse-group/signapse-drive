package com.signapse.drive.lab

import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.text.Normalizer

// Conservative scorer for synthetic cases only. Never dispatches anything.
enum class Action { MAP, STOP, NEXT, MUSIC, HANOI, REJECT }

val expected = listOf(Action.MAP, Action.STOP, Action.NEXT, Action.MUSIC, Action.HANOI,
    Action.REJECT, Action.REJECT)

fun classify(text: String): Action {
    val normalized = Normalizer.normalize(text, Normalizer.Form.NFC).lowercase()
        .replace(Regex("[\\p{P}\\s]+"), " ").trim()
    return when (normalized) {
        "mở bản đồ" -> Action.MAP
        "dừng nhạc", "dừng phát nhạc", "ngừng phát nhạc", "tạm dừng nhạc", "tắt nhạc" -> Action.STOP
        "bài tiếp theo", "bài tiếp" -> Action.NEXT
        "mở nhạc" -> Action.MUSIC
        "chỉ đường đến hà nội" -> Action.HANOI
        else -> Action.REJECT
    }
}

// Only the canonical mono PCM16 WAV files produced by tools/samples.py.
fun pcm(bytes: ByteArray): FloatArray {
    require(bytes.size in 46..384044 && bytes.size % 2 == 0)
    val b = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
    fun label(i: Int) = String(bytes, i, 4, Charsets.US_ASCII)
    require(label(0) == "RIFF" && b.getInt(4) == bytes.size - 8 && label(8) == "WAVE")
    require(label(12) == "fmt " && b.getInt(16) == 16 && b.getInt(20) == 65537)
    require(b.getInt(24) == 16000 && b.getInt(28) == 32000)
    require(b.getShort(32).toInt() == 2 && b.getShort(34).toInt() == 16)
    require(label(36) == "data" && b.getInt(40) == bytes.size - 44)
    return FloatArray((bytes.size - 44) / 2) { b.getShort(44 + 2 * it) / 32768f }
}
