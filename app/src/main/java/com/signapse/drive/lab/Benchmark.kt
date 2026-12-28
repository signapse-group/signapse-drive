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
        val names = if (model == "vi") listOf("encoder-epoch-12-avg-8.int8.onnx",
            "decoder-epoch-12-avg-8.onnx", "joiner-epoch-12-avg-8.int8.onnx", "tokens.txt")
        else listOf("$model-encoder.int8.onnx", "$model-decoder.int8.onnx", "$model-tokens.txt")
        for (name in names + "silero.onnx") {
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

    fun run(model: String, threads: Int, profile: Profile? = null): String = buildString {
        require(model in listOf("tiny", "base", "vi") && threads in 1..2)
        verify(model)
        val start = elapsedRealtime()
        val config = if (model == "vi") {
            OfflineModelConfig(transducer = OfflineTransducerModelConfig(
                encoder = path("encoder-epoch-12-avg-8.int8.onnx"),
                decoder = path("decoder-epoch-12-avg-8.onnx"),
                joiner = path("joiner-epoch-12-avg-8.int8.onnx")),
                tokens = path("tokens.txt"), modelType = "transducer", numThreads = threads)
        } else OfflineModelConfig(
                whisper = OfflineWhisperModelConfig(
                    encoder = path("$model-encoder.int8.onnx"),
                    decoder = path("$model-decoder.int8.onnx"), language = "vi"),
                tokens = path("$model-tokens.txt"), numThreads = threads)
        val recognizer = OfflineRecognizer(config = OfflineRecognizerConfig(modelConfig = config,
            decodingMethod = if (profile?.beam == true) "modified_beam_search" else "greedy_search"))
        try {
            appendLine("model=$model threads=$threads loadMs=${elapsedRealtime()-start} pssKiB=${Debug.getPss()}")
            if (profile != null) {
                appendLine("profile=$profile")
                append(evaluate(recognizer, File(dir, "eval.zip"), profile))
                return@buildString
            }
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
        if (model == "vi") {
            fun clip(id: Int) = pcm(File(dir, "$id.wav").readBytes())
            val template = spectrum(clip(7))
            for (id in listOf(8, 9, 10, 0, 1, 2, 3, 4, 5, 6)) {
                val input = clip(id)
                val begin = elapsedRealtime()
                val score = prefixDistance(template, spectrum(input))
                appendLine("wakeId=$id distance=$score ms=${elapsedRealtime()-begin}")
            }
        }
    }
}
