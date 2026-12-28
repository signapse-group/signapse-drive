package com.signapse.drive.lab

import android.content.Context
import android.os.Debug
import android.os.Process
import android.os.SystemClock.elapsedRealtime
import com.k2fsa.sherpa.onnx.*
import java.io.File
import java.security.MessageDigest
import java.util.Locale

class Benchmark(private val context: Context) {
    private val dir = context.filesDir
    private fun path(name: String) = File(dir, name).absolutePath

    private fun verify(model: String) {
        val pins = context.assets.open("models.sha256").bufferedReader().use { it.readLines() }
        for (suffix in listOf("encoder.int8.onnx", "decoder.int8.onnx", "tokens.txt", "silero.onnx")) {
            val name = if (suffix == "silero.onnx") suffix else "$model-$suffix"
            val digest = MessageDigest.getInstance("SHA-256")
            File(dir, name).inputStream().use { input ->
                val buf = ByteArray(65536)
                while (true) {
                    val n = input.read(buf)
                    if (n < 0) break
                    digest.update(buf, 0, n)
                }
            }
            val hex = digest.digest().joinToString("") { "%02x".format(it) }
            require("$hex  $name" in pins)
        }
    }

    fun run(model: String, threads: Int): String = buildString {
        require(model in listOf("tiny", "base") && threads in 1..2)
        verify(model)
        val start = elapsedRealtime()
        val recognizer = OfflineRecognizer(config = OfflineRecognizerConfig(
            modelConfig = OfflineModelConfig(
                whisper = OfflineWhisperModelConfig(
                    encoder = path("$model-encoder.int8.onnx"),
                    decoder = path("$model-decoder.int8.onnx"), language = "vi"),
                tokens = path("$model-tokens.txt"), numThreads = threads)))
        try {
            appendLine("model=$model threads=$threads loadMs=${elapsedRealtime()-start} pssKiB=${Debug.getPss()}")
            val vad = Vad(config = VadModelConfig(sileroVadModelConfig =
                SileroVadModelConfig(model = path("silero.onnx"), minSilenceDuration = 0.65f)))
            try {
                for (id in expected.indices) {
                    val samples = pcm(File(dir, "$id.wav").readBytes())
                    val t = elapsedRealtime()
                    vad.reset()
                    // VAD measured separately, never trim the input to the A/B comparison.
                    vad.acceptWaveform(samples + FloatArray(16000))
                    vad.flush()
                    val speech = !vad.empty()
                    val vadMs = elapsedRealtime() - t
                    val cpu = Process.getElapsedCpuTime()
                    val begin = elapsedRealtime()
                    val stream = recognizer.createStream()
                    val action = try {
                        stream.acceptWaveform(samples, 16000)
                        recognizer.decode(stream)
                        classify(recognizer.getResult(stream).text)
                    } finally {
                        stream.release()
                    }
                    val ms = elapsedRealtime() - begin
                    val cpuMs = Process.getElapsedCpuTime() - cpu
                    val rtf = String.format(Locale.ROOT, "%.3f", ms * 16.0 / samples.size)
                    appendLine("id=$id speech=$speech vadMs=$vadMs match=${action == expected[id]} " +
                        "decodeMs=$ms cpuMs=$cpuMs rtf=$rtf pssKiB=${Debug.getPss()}")
                }
            } finally {
                vad.release()
            }
        } finally {
            recognizer.release()
        }
    }
}
