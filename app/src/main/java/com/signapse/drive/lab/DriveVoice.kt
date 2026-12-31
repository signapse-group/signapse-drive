package com.signapse.drive.lab

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Handler
import android.os.Looper
import android.os.SystemClock.elapsedRealtime
import com.k2fsa.sherpa.onnx.*
import com.signapse.drive.intent.IntentBridge
import java.io.File
import java.util.concurrent.Executors

// Created only after the model is loaded and recording has started. Clock
// values are monotonic milliseconds. The caller stops on the first failure.
internal class MicGuard(private val start: Long) {
    private var last = start
    private var signal = start
    private var device: Int? = null
    private var readyAt: Long? = null
    val listening get() = readyAt != null

    fun valid(now: Long) = now - last < 800 && now - signal < 1500 &&
        (listening || now - start < 2500)

    fun frame(now: Long, route: Int?, muted: Boolean?, nonzero: Boolean): Boolean {
        if (!valid(now) || muted == true || (listening && muted == null) ||
            (device != null && route != device)) return false
        last = now
        device = route
        if (nonzero) {
            signal = now
            if (!listening && route != null && muted == false) readyAt = now
        }
        return true
    }

    fun noSpeechTimeout(now: Long) = readyAt?.let { now - it >= 5500 } ?: false
}

// Both engines use the same session, intent and verification gates.
private class Recognition(val verdict: Verdict, val expires: Long, val message: String)

private class VoiceEngine(context: Context) : AutoCloseable {
    private val dir = context.filesDir
    private fun path(name: String) = File(dir, name).absolutePath
    private val tiny = context.resources.getBoolean(R.bool.use_tiny_asr)
    private val encoder = if (context.getString(R.string.cabin_pin) == "disabled")
        "r4-encoder.onnx" else "r4-extended.onnx"

    init {
        require(context.getString(R.string.music_verifier_pin) != "disabled")
        Benchmark(context).verify(if (tiny) listOf(TinyChain.MODEL) else listOf(encoder, "r4-decoder.onnx", "r4-joiner.onnx", "tokens.txt"),
            clips = true, music = false, pipeline = true, profile = Profile.BACKGROUND)
    }

    private val intent = IntentBridge(dir)
    private val primary = MusicVerifier.read(File(dir, "music-veto.f32"))
    private val alternate = MusicVerifier.read(File(dir, "music-veto-bed.f32"))
    private val tinyDecoder = if (tiny) TinyChain(dir) else null
    private val asr = if (tiny) null else withCpuProvider(dir, context.resources.getBoolean(R.bool.disable_asr_arena)) { cpu ->
        val model = OfflineModelConfig(transducer = OfflineTransducerModelConfig(
            encoder = path(encoder), decoder = path("r4-decoder.onnx"), joiner = path("r4-joiner.onnx")),
            tokens = path("tokens.txt"), modelType = "transducer", numThreads = 1)
        model.provider = cpu
        OfflineRecognizer(config = OfflineRecognizerConfig(modelConfig = model,
            decodingMethod = "modified_beam_search", maxActivePaths = 16))
    }

    // Keep VAD state local to one turn. Replay resets it before the final pass.
    fun run(id: Long, route: Route, packet: WakePacket?, collect: (Vad) -> FloatArray?): Recognition? {
        var message: Recognition? = null
        withVad(path("silero.onnx"), .45f, .15f) { vad ->
            val raw = collect(vad) ?: return@withVad
            try {
                val replay = Replay(id, route, Profile.BACKGROUND, null, intent, primary, alternate)
                val expires = elapsedRealtime() + 12_000
                val decoder = tinyDecoder ?: OfflineChain(checkNotNull(asr))
                val result = when {
                    packet == null -> replay.run(raw, vad, decoder)
                    !packet.verified(decoder) -> Verdict(Outcome.REJECT)
                    packet.split == 0 -> replay.run(raw, vad, decoder, joined = true)
                    else -> {
                        val command = raw.copyOfRange(packet.split, raw.size)
                        try { replay.run(command, vad, decoder) } finally { command.fill(0f) }
                    }
                }
                message = Recognition(result, expires, when {
                    result.outcome == Outcome.ACCEPT -> "Đã hiểu “${replay.heard.joinToString(" ")}”"
                    result.outcome == Outcome.CONFIRM -> "Bạn nói lại cả câu để xác nhận nhé"
                    result.outcome == Outcome.EXPIRED -> "Đã hết thời gian xử lý"
                    replay.state == SpeechState.NO_SPEECH -> "Chưa nghe thấy giọng nói"
                    replay.state == SpeechState.INCOMPLETE -> "Hãy nói một lệnh trọn câu"
                    else -> "Chưa hiểu lệnh, bạn thử lại nhé"
                })
            } finally {
                raw.fill(0f)
            }
        }
        return message
    }

    override fun close() {
        tinyDecoder?.close()
        asr?.release()
    }
}

// The main looper owns start/cancel and the final delivery. A stale
// worker can finish a native call but can neither deliver nor use the next mic.
internal class DriveVoice(context: Context, private val update: (Stage, String) -> Unit) : AutoCloseable {
    enum class Stage { PREPARING, LISTENING, PROCESSING, RESULT, ERROR }

    private val app = context.applicationContext
    private val main = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private val engines = VoiceCache { VoiceEngine(app) }
    @Volatile private var generation = 0L
    private val focus = VoiceFocus(app) {
        cancel()
        update(Stage.ERROR, "Đã ngắt để nhường âm thanh")
    }
    private val timeout = Runnable {
        cancel()
        update(Stage.ERROR, "Đã hết thời gian, hãy thử lại")
    }

    fun trim() = engines.trim()

    fun cancel() {
        generation++
        focus.release()
        main.removeCallbacks(timeout)
    }

    fun listen(fixture: FloatArray?, ready: () -> Unit, candidate: () -> Unit,
               complete: (WakePacket?) -> Unit) {
        cancel()
        val id = generation
        fun current() = generation == id
        worker.execute {
            if (!current()) return@execute
            val packet = try {
                detectWake(app, fixture, ::current, { main.post { if (current()) ready() } },
                    { main.post { if (current()) candidate() } })
            } catch (_: Exception) { null } catch (_: LinkageError) { null }
            main.post { if (current()) complete(packet) else packet?.audio?.fill(0f) }
        }
    }

    fun start(wav: File? = null, mock: Boolean = false, report: (Verdict, Delivery) -> Unit = { _, _ -> },
              packet: WakePacket? = null, allowed: () -> Boolean = { true }) {
        cancel()
        val id = generation
        val until = elapsedRealtime() + 30_000
        main.postDelayed(timeout, 30_000)
        update(Stage.PREPARING, "Đang chuẩn bị nhận giọng nói")
        fun current() = id == generation && elapsedRealtime() < until
        fun active() = current() && allowed()
        val gate = FinalGate(::active)
        fun post(stage: Stage, text: String, result: Recognition? = null) {
            main.post deliver@{
                if (id != generation) return@deliver
                if (!active()) {
                    timeout.run()
                    return@deliver
                }
                if (stage != Stage.LISTENING) focus.release()
                if (result != null) {
                    val verdict = result.verdict
                    fun finish(delivery: Delivery) {
                        if (!active()) return
                        cancel()
                        update(Stage.RESULT, delivery.message)
                        report(verdict, delivery)
                    }
                    when {
                        wav != null && !mock -> finish(Delivery(false, "Mô phỏng · $text"))
                        verdict.outcome != Outcome.ACCEPT -> finish(Delivery(false, text))
                        !gate.claim(verdict) -> finish(Delivery(false, "Lệnh chưa đủ hoặc chưa hỗ trợ"))
                        else -> dispatch(app, verdict, mock, {
                            active() && elapsedRealtime() < result.expires
                        }, ::finish)
                    }
                    return@deliver
                }
                if (stage == Stage.ERROR) cancel()
                update(stage, text)
            }
        }

        if (wav == null && packet == null && !focus.acquire()) {
            cancel()
            update(Stage.ERROR, "Không thể dùng âm thanh lúc này")
            return
        }
        worker.execute {
            if (!active()) { packet?.audio?.fill(0f); return@execute }
            var failure = "Không nạp được mô hình ngoại tuyến"
            try {
                val result = engines.useEngine { engine ->
                    if (!active()) return@useEngine null
                    val route = when {
                        packet?.split == 0 -> Route.WAKE
                        packet != null || wav == null -> Route.MIC
                        else -> Route.FILE
                    }
                    engine.run(id, route, packet) { vad ->
                        val samples = packet?.audio ?: if (wav != null) {
                            failure = "Không đọc được mẫu âm thanh"
                            require(wav.length() in 46L..384044L)
                            pcm(wav.readBytes())
                        } else {
                            failure = "Không nhận được âm thanh. Kiểm tra mic và quyền thu âm"
                            capture(vad, ::current, { post(Stage.LISTENING, "Bạn có thể nói ngay") },
                                { failure = it })
                        }
                        if (samples == null || !active()) {
                            samples?.fill(0f)
                            return@run null
                        }
                        failure = "Không xử lý được âm thanh"
                        post(Stage.PROCESSING, "Đang nhận diện lệnh")
                        samples
                    }
                }
                if (result != null) post(Stage.RESULT, result.message, result) else post(Stage.ERROR, failure)
            } catch (_: Exception) {
                post(Stage.ERROR, failure)
            } catch (_: LinkageError) {
                post(Stage.ERROR, "Thiết bị không hỗ trợ bộ nhận giọng nói")
            } finally { packet?.audio?.fill(0f) }
        }
    }

    private fun capture(vad: Vad, active: () -> Boolean, ready: () -> Unit,
                        problem: (String) -> Unit): FloatArray? {
        if (!active() || app.checkSelfPermission(Manifest.permission.RECORD_AUDIO) !=
            PackageManager.PERMISSION_GRANTED) return null
        val manager = requireNotNull(app.getSystemService(AudioManager::class.java))
        val format = AudioFormat.Builder().setSampleRate(16000)
            .setChannelMask(AudioFormat.CHANNEL_IN_MONO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build()
        val frame = ShortArray(512)
        val chunk = FloatArray(frame.size)
        val raw = FloatArray(16000 * 12)
        val mic = AudioRecord.Builder().setAudioSource(MediaRecorder.AudioSource.MIC)
            .setAudioFormat(format).setBufferSizeInBytes(32000).build()
        try {
            if (!active()) return null
            mic.startRecording()
            val guard = MicGuard(elapsedRealtime())
            var used = 0
            var count = 0
            var end = 0
            while (active() && used + frame.size <= raw.size) {
                if (!guard.valid(elapsedRealtime())) return null
                val n = mic.read(frame, count, frame.size - count, AudioRecord.READ_NON_BLOCKING)
                if (n < 0) return null
                if (n == 0) {
                    Thread.sleep(8)
                    continue
                }
                count += n
                if (count < frame.size) continue
                count = 0
                val config = mic.activeRecordingConfiguration
                val route = mic.routedDevice?.id
                if (mic.recordingState != AudioRecord.RECORDSTATE_RECORDING || manager.isMicrophoneMute || manager.mode != AudioManager.MODE_NORMAL ||
                    (config != null && config.clientAudioSource != MediaRecorder.AudioSource.MIC) ||
                    app.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
                    return null
                val now = elapsedRealtime()
                val waiting = !guard.listening
                if (!guard.frame(now, route, config?.isClientSilenced, frame.any { it.toInt() != 0 })) return null
                if (waiting && guard.listening) ready()
                for (i in frame.indices) chunk[i] = frame[i] / 32768f
                chunk.copyInto(raw, used)
                used += chunk.size
                vad.acceptWaveform(chunk)
                if (!vad.empty()) {
                    if (end != 0) break
                    vad.pop()
                    end = used
                }
                // Keep an extra 320 ms after Silero's 450 ms silence to veto a restart.
                if (end != 0 && vad.isSpeechDetected()) break
                if (guard.listening && end != 0 && used - end >= 5120) return raw.copyOf(used)
                if (guard.noSpeechTimeout(now) && end == 0 && !vad.isSpeechDetected()) {
                    problem("Chưa nghe thấy giọng nói")
                    return null
                }
            }
            problem("Hãy nói một lệnh ngắn mỗi lần")
            return null
        } finally {
            frame.fill(0)
            chunk.fill(0f)
            raw.fill(0f)
            mic.release()
        }
    }

    override fun close() {
        cancel()
        worker.shutdown()
        engines.close()
    }
}

