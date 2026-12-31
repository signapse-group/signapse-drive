package com.signapse.drive.lab

import com.k2fsa.sherpa.onnx.OfflineRecognizer
import com.k2fsa.sherpa.onnx.OnlineRecognizer

/** File replay uses the same gate and the same intent bridge for both engine families. */
internal interface ChainDecoder {
    fun first(raw: FloatArray, profile: Profile): String
    fun unhinted(samples: FloatArray): List<String>
}

internal class OfflineChain(private val asr: OfflineRecognizer) : ChainDecoder {
    override fun first(raw: FloatArray, profile: Profile): String {
        val stream = asr.createStream()
        return try {
            stream.acceptWaveform(profile.prepare(raw), 16000)
            asr.decode(stream)
            asr.getResult(stream).text
        } finally {
            stream.release()
        }
    }
    override fun unhinted(samples: FloatArray) = transcribe(asr, samples).words
}

// Offline file boundaries are not silent frames. Flush the right context of the exact
// streaming export, including the last, possibly partial, chunk. No microphone wait.
internal fun finalPadding(model: String) = when (model) {
    "vi-c16" -> 450 * 16
    "vi-c32" -> 960 * 16
    else -> error("Unknown streaming export")
}

internal class OnlineChain(private val asr: OnlineRecognizer, model: String) : ChainDecoder {
    private val padding = FloatArray(finalPadding(model))
    // The replay is not paced. Consume 100 ms packets, then finalize once. Partial results
    // are never published to the decision layer. Fresh recurrent state per utterance.
    private fun finalText(samples: FloatArray): String {
        val stream = asr.createStream()
        try {
            val packet = FloatArray(1600)
            for (start in samples.indices step packet.size) {
                val n = minOf(samples.size - start, packet.size)
                samples.copyInto(packet, 0, start, start + n)
                stream.acceptWaveform(if (n == packet.size) packet else packet.copyOf(n), 16000)
                while (asr.isReady(stream)) asr.decode(stream)
            }
            stream.acceptWaveform(padding, 16000)
            while (asr.isReady(stream)) asr.decode(stream)
            stream.inputFinished()
            while (asr.isReady(stream)) asr.decode(stream)
            return asr.getResult(stream).text
        } finally {
            stream.release()
        }
    }

    override fun first(raw: FloatArray, profile: Profile) = finalText(profile.prepare(raw))
    override fun unhinted(samples: FloatArray) = normalizedWords(finalText(samples))
}
