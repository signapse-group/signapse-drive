package com.signapse.drive.lab

import android.os.Debug
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import com.k2fsa.sherpa.onnx.SileroVadModelConfig
import com.k2fsa.sherpa.onnx.Vad
import com.k2fsa.sherpa.onnx.VadModelConfig
import java.io.File
import kotlin.math.abs

private const val FRAME = 512 // 32 ms at 16 kHz
internal data class Endpoint(val segments: Int, val firstReady: Int, val end: Int, val start: Int)

// Replay the same sample clock for both settings. No flush-induced endpoints.
internal fun measure(vad: Vad, raw: FloatArray): Endpoint {
    vad.reset()
    vad.clear()
    val frame = FloatArray(FRAME)
    var count = 0
    var first = -1
    var start = -1
    var end = 0
    for (offset in 0 until raw.size + 16000 step FRAME) {
        val n = (raw.size - offset).coerceIn(0, FRAME)
        if (n > 0) raw.copyInto(frame, 0, offset, offset + n)
        if (n < FRAME) frame.fill(0f, n)
        vad.acceptWaveform(frame)
        while (!vad.empty()) {
            val segment = vad.front()
            if (count++ == 0) {
                first = offset + FRAME
                start = segment.start
            }
            end = segment.start + segment.samples.size
            vad.pop()
        }
    }
    return Endpoint(count, first, end, start)
}

// Preserve the beginning of the recording, including quiet negative prefixes.
// The full recording is the fallback on uncertain boundaries or multiple segments.
internal fun tailLimit(raw: FloatArray, segments: Int, end: Int): Int {
    if (segments != 1 || end !in 1 until raw.size) return raw.size
    val last = raw.indexOfLast { abs(it) > 0.005f }
    if (last < 0) return raw.size
    val limit = maxOf(end, last + 1) + 3200
    return if (limit <= raw.size - 1600) limit else raw.size
}

// Keep short commands untouched. Only the first recognition can use this input.
// The verification pass always receives the original waveform.
internal fun firstPass(raw: FloatArray, profile: Profile, endpoint: Endpoint): FloatArray {
    if (!profile.compact || raw.size <= 32000) return raw
    val limit = tailLimit(raw, endpoint.segments, endpoint.end)
    return if (limit == raw.size) raw else raw.copyOf(limit)
}

internal data class Decode(val words: List<String>, val cpuUs: Long)

internal fun transcribe(recognizer: OfflineRecognizer, input: FloatArray): Decode {
    val started = Debug.threadCpuTimeNanos()
    val stream = recognizer.createStream()
    val text = try {
        stream.acceptWaveform(input, 16000)
        recognizer.decode(stream)
        recognizer.getResult(stream).text
    } finally {
        stream.release()
    }
    val us = (Debug.threadCpuTimeNanos() - started) / 1000
    return Decode(normalizedWords(text), us)
}

internal inline fun withVad(model: String, silence: Float, speech: Float, use: (Vad) -> Unit) {
    val detector = Vad(config = VadModelConfig(sileroVadModelConfig =
        SileroVadModelConfig(model = model, minSilenceDuration = silence, minSpeechDuration = speech)))
    try { use(detector) } finally { detector.release() }
}

// No intent classifier, hints or dispatch. Both decodes have identical leading audio.
internal fun probeAudio(recognizer: OfflineRecognizer, zip: File, model: String): String = buildString {
    withVad(model, 0.65f, 0.25f) { control ->
        withVad(model, 0.45f, 0.25f) { fast ->
            withVad(model, 0.45f, 0.15f) { brief ->
                val random = kotlin.random.Random(42)
                val controls = listOf(FloatArray(16000), FloatArray(16000) { (random.nextFloat() - 0.5f) * 0.1f },
                    FloatArray(16000) { if (it % 1500 == 0) 0.8f else 0f })
                for ((i, sample) in controls.withIndex()) {
                    appendLine("noiseId=$i segments650=${measure(control, sample).segments} " +
                        "segments450=${measure(fast, sample).segments} segmentsBrief=${measure(brief, sample).segments}")
                }
                forEachClip(zip) { id, raw, reference ->
                    val a = measure(control, raw)
                    val b = measure(fast, raw)
                    val c = measure(brief, raw)
                    val limit = tailLimit(raw, b.segments, b.end)
                    val full = Profile.PAD100.prepare(raw)
                    val trimmed = if (limit == raw.size) full else full.copyOf(full.size - raw.size + limit)
                    // Alternate decode order. Identical audio needs just one inference.
                    val early = if (id % 2 == 1 && trimmed !== full) transcribe(recognizer, trimmed) else null
                    val base = transcribe(recognizer, full)
                    val trial = early ?: if (trimmed === full) base else transcribe(recognizer, trimmed)
                    appendLine("audioId=$id samples=${raw.size} used=$limit words=${reference.size} " +
                        "segments650=${a.segments} segments450=${b.segments} segmentsBrief=${c.segments} " +
                        "ready650=${a.firstReady} ready450=${b.firstReady} " +
                        "errors=${edits(reference, base.words)} trialErrors=${edits(reference, trial.words)} " +
                        "changed=${base.words != trial.words} cpuUs=${base.cpuUs} trialCpuUs=${trial.cpuUs}")
                }
            }
        }
    }
}
