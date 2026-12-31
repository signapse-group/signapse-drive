package com.signapse.drive.lab

import org.json.JSONArray
import java.io.File

private object TinyNative {
    init { System.loadLibrary("drive_tiny") }
    external fun open(model: String, vad: String): Long
    external fun start(model: Long, samples: FloatArray): Long
    external fun next(file: Long): ByteArray?
    external fun finish(file: Long)
    external fun close(model: Long)
}

// One model per VoiceCache. No decoder history survives a recording or a verification pass.
internal class TinyChain(dir: File) : ChainDecoder, AutoCloseable {
    private var model = TinyNative.open(File(dir, MODEL).path, File(dir, "silero.onnx").path)
        .also { check(it != 0L) }

    @Synchronized
    private fun decode(samples: FloatArray): String {
        check(model != 0L)
        if (samples.isEmpty()) return ""
        val file = TinyNative.start(model, samples)
        check(file != 0L)
        return try {
            buildString {
                while (true) {
                    val bytes = TinyNative.next(file) ?: break
                    val words = JSONArray(bytes.decodeToString(throwOnInvalidSequence = true))
                    for (i in 0 until words.length()) {
                        if (isNotEmpty()) append(' ')
                        append(words.getJSONObject(i).getString(WORD_TEXT))
                    }
                }
            }
        } finally {
            TinyNative.finish(file)
        }
    }

    override fun first(raw: FloatArray, profile: Profile) = decode(raw)
    override fun unhinted(samples: FloatArray) = normalizedWords(decode(samples))

    @Synchronized
    override fun close() {
        if (model != 0L) TinyNative.close(model)
        model = 0L
    }

    companion object {
        private const val WORD_TEXT = "text"
        const val MODEL = "vi-tdt.tzf"
    }
}
