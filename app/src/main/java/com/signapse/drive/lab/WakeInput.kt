package com.signapse.drive.lab

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.*
import android.os.SystemClock.elapsedRealtime
import java.io.File

// Only an ONSET proposal can allocate a bounded command window. Keep the
// preceding context and the same recorder through the end of the command.
internal class WakePacket(val audio: FloatArray, val onset: Int, val split: Int, val end: Int) {
    var check = "PENDING"
        private set
    fun verified(asr: ChainDecoder): Boolean {
        // WakeOnset proposes after 113 or 114 ticks, then R waits 35 + 20.
        check = "SHORT"
        if (audio.size < end + MORE_TICKS * 160) return false
        for (size in intArrayOf(end, end + MORE_TICKS * 160)) {
            val window = audio.copyOf(size)
            val words = try {
                check = "LEAD"
                if (size == end && strongLeadIn(window, onset)) return false
                asr.unhinted(window)
            } finally { window.fill(0f) }
            check = if (size == end) "FIRST" else "SECOND"
            if (!wakePrefix(words)) return false
        }
        if (split > 0) {
            check = "BOUNDARY"
            val prefix = audio.copyOf(split)
            try {
                if (asr.unhinted(prefix) != listOf("trợ", "lý", "ơi")) return false
            } finally { prefix.fill(0f) }
        }
        check = if (split > 0) "SPLIT" else "JOINED"
        return true
    }
}

internal fun detectWake(app: Context, fixture: FloatArray?, active: () -> Boolean,
                        ready: () -> Unit, candidate: () -> Unit): WakePacket? {
    Benchmark(app).verify(emptyList(), true, false, false, Profile.ONSET)
    val prefix = WakePrefixModel.read(File(app.filesDir, "wake-prefix.f32"))
    var packet: WakePacket? = null
    withVad(File(app.filesDir, "silero.onnx").absolutePath, .45f, .15f) { vad ->
        var segments = 0
        var firstEnd = -1
        var lastEnd = -1
        var tick = 0
        val detector = WakeOnset({ frame ->
            vad.acceptWaveform(frame)
            while (!vad.empty()) {
                vad.pop()
                if (segments++ == 0) firstEnd = tick
                lastEnd = tick
            }
            vad.isSpeechDetected()
        }, { vad.reset(); vad.clear() }, prefix::score)
        val half = 32000
        val ring = FloatArray(half * 2)
        var raw: FloatArray? = null
        var start = -1
        var origin = 0
        var verifyEnd = 0
        fun feed(frame: FloatArray): Boolean {
            val offset = tick * 160 % half
            frame.copyInto(ring, offset)
            frame.copyInto(ring, offset + half)
            val found = detector.advance(ring, offset, tick)
            if (start < 0 && found >= 0) {
                start = found
                verifyEnd = (tick + 36 - maxOf(0, start - 80)) * 160
                origin = maxOf(0, start - 80)
                val count = (tick - origin) * 160
                raw = FloatArray(12 * 16000)
                ring.copyInto(raw!!, 0, offset + half - count, offset + half)
                candidate()
            }
            raw?.let { buffer ->
                val size = (tick + 1 - origin) * 160
                frame.copyInto(buffer, size - 160)
                if (size == buffer.size || segments > 2) return false
                if (!vad.isSpeechDetected() && lastEnd >= 0 && tick - start >= 168 &&
                    tick - lastEnd >= (if (segments == 1) 200 else 32)) {
                    val split = if (segments == 2) (firstEnd - origin) * 160 else 0
                    if (segments == 1 || split > 0)
                        packet = WakePacket(buffer.copyOf(size), (start - origin) * 160, split, verifyEnd)
                    return false
                }
            }
            if (start < 0 && lastEnd >= 0 && tick - lastEnd > 120 && !vad.isSpeechDetected()) {
                segments = 0
                lastEnd = -1
            }
            tick++
            // Reset before the sample counter can overflow.
            if (tick >= 10_000_000 && start < 0) {
                detector.reset()
                tick = 0
                segments = 0
                lastEnd = -1
                ring.fill(0f)
            }
            return true
        }
        try {
            if (fixture != null) {
                ready()
                for (i in 0..fixture.size - 160 step 160)
                    if (!active() || !feed(fixture.copyOfRange(i, i + 160))) break
            } else if (active()) readWakeMic(app, active, ready, ::feed)
        } finally {
            raw?.fill(0f)
            ring.fill(0f)
        }
    }
    return packet
}

private fun readWakeMic(app: Context, active: () -> Boolean, ready: () -> Unit,
                        feed: (FloatArray) -> Boolean) {
    fun permitted() = app.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
    check(permitted())
    val manager = requireNotNull(app.getSystemService(AudioManager::class.java))
    val mic = AudioRecord.Builder().setAudioSource(MediaRecorder.AudioSource.MIC)
        .setAudioFormat(AudioFormat.Builder().setSampleRate(16000).setChannelMask(AudioFormat.CHANNEL_IN_MONO)
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT).build()).setBufferSizeInBytes(32000).build()
    val samples = ShortArray(160)
    val frame = FloatArray(160)
    try {
        if (!active()) return
        mic.startRecording()
        val guard = MicGuard(elapsedRealtime())
        var used = 0
        while (active()) {
            check(guard.valid(elapsedRealtime()))
            val n = mic.read(samples, used, samples.size - used, AudioRecord.READ_NON_BLOCKING)
            check(n >= 0)
            if (n == 0) { Thread.sleep(8); continue }
            used += n
            if (used < samples.size) continue
            used = 0
            val config = mic.activeRecordingConfiguration
            val waiting = !guard.listening
            check(permitted() && !manager.isMicrophoneMute && manager.mode == AudioManager.MODE_NORMAL &&
                mic.recordingState == AudioRecord.RECORDSTATE_RECORDING &&
                (config == null || config.clientAudioSource == MediaRecorder.AudioSource.MIC) &&
                guard.frame(elapsedRealtime(), mic.routedDevice?.id, config?.isClientSilenced,
                    samples.any { it.toInt() != 0 }))
            if (!guard.listening) continue
            if (waiting) ready()
            for (i in samples.indices) frame[i] = samples[i] / 32768f
            if (!feed(frame)) break
        }
    } finally {
        mic.release()
        samples.fill(0)
        frame.fill(0f)
    }
}
