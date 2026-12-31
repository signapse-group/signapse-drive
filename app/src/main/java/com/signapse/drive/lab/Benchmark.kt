package com.signapse.drive.lab

import android.content.Context
import android.os.Debug
import android.os.Process
import android.os.SystemClock.elapsedRealtime
import com.k2fsa.sherpa.onnx.*
import java.io.File
import java.security.MessageDigest
import java.util.Locale

// Worker-thread scheduler delay excludes time blocked on I/O. Some Android builds
// restrict procfs, so unavailable counters must remain distinct from zero.
internal data class LoadSample(
    val wall: Long = elapsedRealtime(),
    val cpu: Long = Debug.threadCpuTimeNanos(),
    val waitNs: Long? = counter("thread-self/schedstat") { it.split(' ').getOrNull(1) },
    val readBytes: Long? = counter("self/io") { it.substringAfter("read_bytes: ", "").substringBefore('\n') }
) {
    fun since(from: LoadSample, phase: String): String {
        fun delta(a: Long?, b: Long?, unit: Long) =
            if (a != null && b != null && b >= a) (b - a) / unit else -1L
        return "${phase}CpuMs=${(cpu-from.cpu)/1_000_000} " +
            "${phase}WaitMs=${delta(from.waitNs, waitNs, 1_000_000)} " +
            "${phase}ReadKiB=${delta(from.readBytes, readBytes, 1024)}"
    }
}

private fun counter(path: String, extract: (String) -> String?): Long? =
    try {
        extract(File("/proc/$path").readText())?.toLongOrNull()
    } catch (_: java.io.IOException) {
        null
    } catch (_: SecurityException) {
        null
    }

private fun memoryKiB(key: String) = counter("meminfo") { text ->
    text.lineSequence().firstOrNull { it.startsWith("$key:") }
        ?.substringAfter(':')?.trim()?.substringBefore(' ')
} ?: -1

// Sherpa 1.13.8 reads CPU options during session creation. Use an app-private
// file with fixed contents, never a path or provider setting from a batch.
internal inline fun <T> withCpuProvider(directory: File, noArena: Boolean, create: (String) -> T): T {
    if (!noArena) return create("cpu")
    val file = File.createTempFile("drive-asr-", ".conf", directory)
    try {
        file.writeText("EnableCpuMemArena=0\n", Charsets.US_ASCII)
        return create("cpu:${file.absolutePath}")
    } finally {
        file.delete()
    }
}

class Benchmark(private val context: Context, private val onLoaded: () -> Unit = {}) {
    private val dir = context.filesDir
    private val verifierPin = context.getString(R.string.music_verifier_pin)
    private fun path(name: String) = File(dir, name).absolutePath

    internal fun verify(names: List<String>, clips: Boolean, music: Boolean, pipeline: Boolean, profile: Profile?) {
        fun pins(name: String) = context.assets.open(name).bufferedReader().use { it.readLines() }
        val allowed = pins("models.sha256") + pins("r4.sha256") + pins("r1.sha256")
        val buf = ByteArray(65536)
        val files = names.toMutableList()
        if (clips) files.add("silero.onnx")
        if (music) files.add("vocab.txt")
        if (pipeline) files.addAll(listOf("svm.f32", "svm.json", "ft.f32", "ft.json"))
        if (pipeline && verifierPin != "disabled") files.add("music-veto.f32")
        if (profile == Profile.PREFIX || profile == Profile.ONSET) files.add("wake-prefix.f32")
        if (profile == Profile.BACKGROUND) files.add("music-veto-bed.f32")
        for (name in files) {
            val digest = MessageDigest.getInstance("SHA-256")
            File(dir, name).inputStream().use { input ->
                while (true) {
                    val n = input.read(buf)
                    if (n < 0) break
                    digest.update(buf, 0, n)
                }
            }
            val hex = digest.digest().joinToString("") { "%02x".format(it) }
            when (name) {
                TinyChain.MODEL -> require(hex == context.getString(R.string.tiny_pin))
                "extended.onnx" -> require(hex == context.getString(R.string.encoder_pin))
                "r4-extended.onnx" -> require(hex == context.getString(R.string.cabin_pin))
                "r4.ort" -> require(hex == context.getString(R.string.ort_pin))
                "music-veto.f32" -> require(hex == verifierPin)
                "wake-prefix.f32" -> require(hex == context.getString(R.string.wake_prefix_pin))
                "music-veto-bed.f32" -> require(hex == context.getString(R.string.music_bed_pin))
                "vocab.txt" -> require(hex == "ab5caba0472665f754bd0991c38186bfee9e6bb692b86b9b15f80b7d70865111")
                else -> require("$hex  $name" in allowed)
            }
        }
    }

    fun run(model: String, threads: Int, profile: Profile?, clips: Boolean, human: Boolean,
            route: Route? = null, duration: Int = 0, recording: FloatArray? = null): String = buildString {
        require((route == Route.MIC) == (recording != null))
        val online = model in listOf("vi-c16", "vi-c32")
        require((online || model in listOf("tiny", "base", "vi", "vi-opt", "vi-r4", "vi-r4-opt", "vi-r4-ort")) &&
            threads in 1..2)
        if (online) require(route != null && profile in listOf(Profile.PAD100, Profile.BEAM16, Profile.STABLE))
        val vi = model.startsWith("vi")
        val cabin = model.startsWith("vi-r4")
        val encoder = when (model) {
            "vi-opt" -> "extended.onnx"
            "vi-r4" -> "r4-encoder.onnx"
            "vi-r4-opt" -> "r4-extended.onnx"
            "vi-r4-ort" -> "r4.ort"
            "vi-c16", "vi-c32" -> "${model.removePrefix("vi-")}-encoder.onnx"
            else -> "encoder-epoch-12-avg-8.int8.onnx"
        }
        val decoder = when {
            online -> "r1-decoder.onnx"
            cabin -> "r4-decoder.onnx"
            else -> "decoder-epoch-12-avg-8.onnx"
        }
        val joiner = when {
            online -> "r1-joiner.onnx"
            cabin -> "r4-joiner.onnx"
            else -> "joiner-epoch-12-avg-8.int8.onnx"
        }
        val names = if (vi) listOf(encoder, decoder, joiner, "tokens.txt")
            else listOf("$model-encoder.int8.onnx", "$model-decoder.int8.onnx", "$model-tokens.txt")
        val available = memoryKiB("MemAvailable")
        val swap = memoryKiB("SwapFree")
        val before = LoadSample()
        val music = profile == Profile.MUSIC || profile?.guarded == true
        require(!music || vi)
        require(profile !in listOf(Profile.AUDIO, Profile.VERIFY) || (vi && !clips))
        require(profile != Profile.VERIFY || !human)
        val stream = profile?.stream == true
        val noArena = vi && !online && (stream || route != null) &&
            context.resources.getBoolean(R.bool.disable_asr_arena)
        require(!stream || (vi && human && !clips && route == null))
        if (!stream && duration != 0) require(route == Route.FILE && !human && duration in 5..7200)
        if (route != null) require(vi && !clips && profile in listOf(
            Profile.PAD100, Profile.BEAM16, Profile.RECHECK, Profile.STABLE, Profile.ALIGN300,
            Profile.COMPACT, Profile.REPEAT, Profile.PREFIX, Profile.BACKGROUND))
        if (profile == Profile.BACKGROUND) require(route != Route.WAKE && verifierPin != "disabled")
        if (profile == Profile.PREFIX) require(route == Route.WAKE && !online)
        require(profile?.stable != true || route != null)
        fun checkAssets() = verify(names, clips || profile == Profile.AUDIO || route != null,
            music, route != null, profile)
        if (!stream) checkAssets()
        val start = LoadSample()
        fun reportLoad() {
            val ready = LoadSample()
            onLoaded()
            appendLine("model=$model threads=$threads loadMs=${ready.wall-start.wall} pssKiB=${Debug.getPss()} " +
                "verifyMs=${start.wall-before.wall} readyMs=${ready.wall-before.wall} " +
                start.since(before, "verify") + " " + ready.since(start, "load") +
                " availableKiB=$available swapFreeKiB=$swap arenaDisabled=${if (noArena) 1 else 0}")
        }
        val method = if (profile?.beam == true) "modified_beam_search" else "greedy_search"
        val batch = File(dir, if (human) "human.zip" else "eval.zip")
        fun afterRelease() {
            appendLine("releasedPssKiB=${Debug.getPss()}")
            if (duration >= 300) {
                android.os.SystemClock.sleep(60000)
                appendLine("idle60PssKiB=${Debug.getPss()}")
            }
        }
        if (online) {
            val settings = OnlineRecognizerConfig(
                modelConfig = OnlineModelConfig(transducer = OnlineTransducerModelConfig(
                    encoder = path(encoder), decoder = path(decoder), joiner = path(joiner)),
                    tokens = path("tokens.txt"), numThreads = threads, modelType = "zipformer2"),
                enableEndpoint = false, decodingMethod = method, maxActivePaths = 16)
            val recognizer = OnlineRecognizer(config = settings)
            try {
                reportLoad()
                appendLine("profile=$profile")
                append(runPipeline(dir, batch, OnlineChain(recognizer, model), requireNotNull(profile),
                    requireNotNull(route), before.wall, duration, recording, verifierPin != "disabled"))
            } finally {
                recognizer.release()
                afterRelease()
            }
            return@buildString
        }
        val config = if (vi) {
            OfflineModelConfig(transducer = OfflineTransducerModelConfig(
                encoder = path(encoder),
                decoder = path(decoder),
                joiner = path(joiner)),
                tokens = path("tokens.txt"), modelType = "transducer", numThreads = threads)
        } else OfflineModelConfig(
                whisper = OfflineWhisperModelConfig(
                    encoder = path("$model-encoder.int8.onnx"),
                    decoder = path("$model-decoder.int8.onnx"), language = "vi"),
                tokens = path("$model-tokens.txt"), numThreads = threads)
        if (music) {
            config.modelingUnit = "bpe"
            config.bpeVocab = path("vocab.txt")
        }
        val options = OfflineRecognizerConfig(modelConfig = config, decodingMethod = method)
        fun loadOffline() = withCpuProvider(dir, noArena) { provider ->
            config.provider = provider
            OfflineRecognizer(config = options)
        }
        if (music || profile == Profile.BEAM16 || profile?.stable == true) options.maxActivePaths = 16
        if (music) options.hotwordsScore = 2f
        if (stream) {
            appendLine("model=$model threads=$threads lazy=true")
            appendLine("profile=$profile")
            fun replay(onset: WakeOnset?) {
                append(runWakeStream(File(dir, "human.zip"), duration, profile != Profile.STREAM, noArena, onset) {
                    checkAssets()
                    loadOffline()
                })
            }
            if (profile == Profile.ONSET) {
                verify(emptyList(), true, false, false, profile)
                val prefix = WakePrefixModel.read(File(dir, "wake-prefix.f32"))
                withVad(path("silero.onnx"), .45f, .15f) { vad ->
                    replay(WakeOnset({ frame ->
                        vad.acceptWaveform(frame)
                        while (!vad.empty()) vad.pop()
                        vad.isSpeechDetected()
                    }, { vad.reset(); vad.clear() }, prefix::score))
                }
            } else replay(null)
            return@buildString
        }
        val recognizer = loadOffline()
        try {
            reportLoad()
            if (!clips) {
                requireNotNull(profile)
                appendLine("profile=$profile")
                if (route != null) {
                    append(runPipeline(dir, batch, OfflineChain(recognizer), profile, route, before.wall,
                        duration, recording, verifierPin != "disabled"))
                    return@buildString
                }
                when (profile) {
                    Profile.AUDIO -> append(probeAudio(recognizer, batch, path("silero.onnx")))
                    Profile.VERIFY -> append(probeWake(dir, recognizer))
                    else -> append(evaluate(recognizer, batch, profile))
                }
                return@buildString
            }
            if (profile != null) appendLine("profile=$profile")
            val vad = Vad(config = VadModelConfig(sileroVadModelConfig =
                SileroVadModelConfig(model = path("silero.onnx"), minSilenceDuration = 0.65f)))
            try {
                for (id in expected.indices) {
                    val samples = pcm(File(dir, "$id.wav").readBytes())
                    val t = elapsedRealtime()
                    vad.reset()
                    // VAD measured separately, never trim the input to the A/B comparison.
                    vad.acceptWaveform(samples.copyOf(samples.size + 16000))
                    vad.flush()
                    val speech = !vad.empty()
                    val vadMs = elapsedRealtime() - t
                    val cpu = Process.getElapsedCpuTime()
                    val begin = elapsedRealtime()
                    val result = recognize(recognizer, samples, profile ?: Profile.BASE)
                    val ms = elapsedRealtime() - begin
                    val cpuMs = Process.getElapsedCpuTime() - cpu
                    val rtf = String.format(Locale.ROOT, "%.3f", ms * 16.0 / samples.size)
                    appendLine("id=$id speech=$speech vadMs=$vadMs match=${result.action == expected[id]} " +
                        "confirm=${result.confirm} " +
                        "decodeMs=$ms cpuMs=$cpuMs rtf=$rtf pssKiB=${Debug.getPss()}")
                }
            } finally {
                vad.release()
            }
        } finally {
            recognizer.release()
            if (route != null) afterRelease()
        }
        appendLine("releasedPssKiB=${Debug.getPss()}")
        if (vi) {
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
