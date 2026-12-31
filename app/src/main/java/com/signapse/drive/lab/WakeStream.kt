package com.signapse.drive.lab

import android.os.Debug
import android.os.Process
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import java.io.File
import java.util.zip.ZipFile

/** Subsequence DTW with a free start and bounded path duration. One column per 10 ms. */
internal class WakePath(private val pattern: List<DoubleArray>, private val threshold: Double) {
    init { require(pattern.size in 2..100) }
    private val cost = DoubleArray(pattern.size + 1) { Double.POSITIVE_INFINITY }
    private val onset = IntArray(cost.size)
    private var last = -1

    fun reset() {
        cost.fill(Double.POSITIVE_INFINITY)
        last = -1
    }

    fun advance(frame: DoubleArray, tick: Int): Int {
        if (tick - last > 12) cost.fill(Double.POSITIVE_INFINITY)
        last = tick
        var diagonal = 0.0
        var start = tick
        cost[0] = 0.0
        onset[0] = tick
        for (i in 1..pattern.size) {
            var best = diagonal
            var from = start
            if (cost[i] < best) { best = cost[i]; from = onset[i] }
            if (cost[i-1] < best) { best = cost[i-1]; from = onset[i-1] }
            diagonal = cost[i]
            start = onset[i]
            val ref = pattern[i-1]
            var d = 0.0
            for (k in ref.indices) {
                val delta = frame[k] - ref[k]
                d += delta * delta
            }
            cost[i] = if (tick - from >= pattern.size * 2) Double.POSITIVE_INFINITY else best + d
            onset[i] = from
        }
        val length = tick - onset.last() + 1
        return if (length in pattern.size/2..pattern.size*2 && cost.last() <= threshold * pattern.size)
            onset.last() else -1
    }
}

/** Playback state is supplied by the simulated player, independent of ASR and expected words. */
internal class PlaybackGate {
    private var mutedUntil = -1
    fun muted(tick: Int, playing: Boolean): Boolean {
        if (playing) mutedUntil = tick + 25
        return tick <= mutedUntil
    }
}

internal enum class WakeDecision { IGNORE, WAIT, ACCEPT }

// With no following word the ASR window may still be inside the final vowel.
// Read 200 ms more from the source, never pad or invent audio at EOF.
internal const val MORE_TICKS = 20
internal fun checkCall(words: List<String>, second: Boolean, canExtend: Boolean,
                       requireRepeat: Boolean = false): WakeDecision = when {
    !wakePrefix(words) -> WakeDecision.IGNORE
    second || (!requireRepeat && words.size > 3) -> WakeDecision.ACCEPT
    canExtend -> WakeDecision.WAIT
    else -> WakeDecision.IGNORE
}

// A wake is expected at the onset of a request, not mid-sentence. In the lab,
// compare the 500 ms ending 100 ms before DTW onset with the loudest 100 ms
// starting at/after onset. Never veto a call without enough prior context.
internal fun strongLeadIn(input: FloatArray, onset: Int): Boolean {
    if (onset < 9600 || onset > input.size - 1600) return false
    fun energy(start: Int, end: Int): Double {
        var total = 0.0
        for (i in start until end) {
            val sample = input[i].toDouble()
            total += sample * sample
        }
        return total
    }
    val previous = energy(onset - 9600, onset - 1600)
    if (previous == 0.0) return false
    var window = energy(onset, onset + 1600)
    var peak = window
    for (i in onset + 1600..input.size - 160 step 160) {
        window += energy(i, i + 160) - energy(i - 1600, i - 1440)
        peak = maxOf(peak, window)
    }
    // Veto only. Require roughly 6 dB of separation. The ASR still sees
    // the whole original window including the leading words.
    return previous * 4 >= peak * 5
}

/** A single detector for the sequential replay and the wake-to-command fixture path. */
internal class WakeTrigger(single: List<DoubleArray>, connected: List<DoubleArray>, reducedGain: Boolean = false) {
    private val isolated = WakePath(single, if (reducedGain) .37 else .32)
    private val joined = WakePath(connected.take(40), if (reducedGain) .275 else .225)
    init { require(connected.size >= 40) }

    fun reset() {
        isolated.reset()
        joined.reset()
    }

    fun advance(frame: DoubleArray, tick: Int): Int {
        val a = isolated.advance(frame, tick)
        val b = joined.advance(frame, tick)
        return if (b < 0) a else if (a < 0) b else minOf(a, b)
    }
}

/** Sequential replay with no alignment supplied to the detector. No microphone or actions. */
internal fun runWakeStream(file: File, keepSeconds: Int, bandCheck: Boolean, noArena: Boolean,
                           onsetGate: WakeOnset?,
                           load: () -> OfflineRecognizer): String = ZipFile(file).use { zip ->
    require(keepSeconds in listOf(5, 60, 180))
    fun template(name: String): FloatArray {
        val entry = requireNotNull(zip.getEntry(name))
        require(entry.size in 46..384044)
        return pcm(zip.getInputStream(entry).use { it.readBytes() })
    }
    val isolatedAudio = template("single.wav")
    val connectedAudio = template("connected.wav")
    val single = spectrum(isolatedAudio)
    val connected = spectrum(connectedAudio)
    val bandGate = if (bandCheck) WakeBandGate(isolatedAudio, connectedAudio) else null
    val trigger = WakeTrigger(single, connected)
    val reduced = WakeTrigger(single, connected, reducedGain = true)
    val entry = requireNotNull(zip.getEntry("audio.pcm"))
    require(entry.size in listOf(400L * 32000, 640L * 32000, 1800L * 32000))
    val ticks = (entry.size / 320).toInt()
    val playback = zip.getEntry("playback.bin")?.let {
        require(it.size == ticks.toLong())
        zip.getInputStream(it).use { bytes -> bytes.readBytes() }
    }
    val gate = PlaybackGate()
    val features = SpectrumFrame(dualGain = true)
    val capacity = 260
    val half = capacity * 160
    val ring = FloatArray(half * 2)
    val bytes = ByteArray(320)
    var candidates = 0
    var filtered = 0
    var bandRejected = 0
    var fromOnset = false
    var onsetCandidates = 0
    var onsetConfirmed = 0
    var extra = 0
    var verified = 0
    var playbackHits = 0
    var next = 0
    var checkAt = -1
    var extending = false
    var extensions = 0
    var rechecks = 0
    var start = 0
    var asrUs = 0L
    var loads = 0
    var coldMs = 0L
    var maxColdMs = 0L
    var slowest = "slowCpuMs=-1 slowWaitMs=-1 slowReadKiB=-1"
    var residentTicks = 0
    var activeMaxKiB = 0L
    var expiresAt = -1
    var recognizer: OfflineRecognizer? = null
    var mutedTicks = 0
    var muted = false
    val standby = Debug.getPss()
    val hitSlots = mutableSetOf<Int>()
    val begin = System.nanoTime()
    val cpu = Process.getElapsedCpuTime()
    fun scan(stream: java.io.InputStream) {
        for (tick in 0 until ticks) {
            stream.readFully(bytes)
            if (recognizer != null && tick >= expiresAt) {
                recognizer?.release()
                recognizer = null
            }
            if (recognizer != null) residentTicks++
            if (gate.muted(tick, playback?.get(tick) == 1.toByte())) {
                if (!muted) {
                    trigger.reset()
                    reduced.reset()
                    onsetGate?.reset()
                    ring.fill(0f)
                    checkAt = -1
                    extending = false
                    muted = true
                }
                mutedTicks++
                continue
            }
            muted = false
            // Mirror the circular buffer so both the current frame and the ASR window are contiguous.
            val offset = (tick % capacity) * 160
            for (i in 0 until 160) {
                val value = ((bytes[2*i].toInt() and 255) or (bytes[2*i+1].toInt() shl 8)) / 32768f
                ring[offset+i] = value
                ring[offset+i+half] = value
            }
            val proposed = onsetGate?.advance(ring, offset, tick) ?: -1
            if (tick > 0 && features.read(ring, offset + half - 160)) {
                val original = trigger.advance(features.energy, tick)
                val alternate = if (features.quietReady) reduced.advance(features.quiet, tick) else -1
                val found = if (original >= 0) original else alternate
                if (tick >= next && checkAt < 0 && found >= 0) {
                    fromOnset = false
                    if (original < 0) extra++
                    start = found
                    checkAt = minOf(tick + 35, ticks - 1)
                    candidates++
                }
            }
            if (proposed >= 0 && tick >= next && checkAt < 0) {
                fromOnset = true
                onsetCandidates++
                candidates++
                start = proposed
                checkAt = minOf(tick + 35, ticks - 1)
            }
            if (tick == checkAt) {
                val end = offset + half + 160
                // Keep preceding speech so that an embedded keyword is not promoted to a prefix.
                val count = (tick + 1 - maxOf(0, start - 80)).coerceAtMost(capacity)
                val audio = ring.copyOfRange(end - count*160, end)
                val onset = (count - (tick + 1 - start)) * 160
                val background = !extending && strongLeadIn(audio, onset)
                if (background || (!fromOnset && !extending && bandGate != null && !bandGate.allows(audio, onset))) {
                    if (!background) bandRejected++
                    filtered++
                    next = tick + 100
                    checkAt = -1
                    continue
                }
                val asr = recognizer ?: run {
                    val loading = LoadSample()
                    val fresh = load()
                    val loaded = LoadSample()
                    val duration = loaded.wall - loading.wall
                    coldMs += duration
                    if (duration > maxColdMs) {
                        maxColdMs = duration
                        slowest = loaded.since(loading, "slow")
                    }
                    loads++
                    recognizer = fresh
                    fresh
                }
                val check = transcribe(asr, audio)
                activeMaxKiB = maxOf(activeMaxKiB, Debug.getPss())
                asrUs += check.cpuUs
                val decision = checkCall(check.words, extending,
                    tick + MORE_TICKS < ticks && count + MORE_TICKS <= capacity, requireRepeat = fromOnset)
                if (extending) rechecks++ else next = tick + 100
                // A rejected candidate must not cut short the cache window of a real wake.
                val ttl = if (decision == WakeDecision.ACCEPT) maxOf(60, keepSeconds) else keepSeconds
                expiresAt = maxOf(expiresAt, tick + ttl * 100)
                if (decision == WakeDecision.WAIT) {
                    extending = true
                    extensions++
                    checkAt = tick + MORE_TICKS
                    continue
                }
                if (decision == WakeDecision.ACCEPT) {
                    if (fromOnset) onsetConfirmed++
                    verified++
                    hitSlots.add(start / 400)
                    if (playback?.get(start / 400 * 400) == 1.toByte()) playbackHits++
                }
                extending = false
                checkAt = -1
            }
        }
    }
    try {
        zip.getInputStream(entry).buffered().use(::scan)
    } finally {
        recognizer?.release()
    }
    val wall = (System.nanoTime() - begin) / 1_000_000
    val used = Process.getElapsedCpuTime() - cpu
    // Read labels only after the entire audio has run and ASR has been released.
    val scoring = zip.getEntry("slots.bin")?.let {
        require(it.size == ticks / 400L)
        scoreWakeSlots(zip.getInputStream(it).use { bytes -> bytes.readBytes() }, hitSlots)
    }
    "streamSeconds=${ticks/100} candidates=$candidates verified=$verified hitSlots=${hitSlots.size} " +
        "cpuMs=$used wallMs=$wall asrCpuUs=$asrUs pssKiB=${Debug.getPss()} " +
        "standbyKiB=$standby loads=$loads coldMs=$coldMs mutedTicks=$mutedTicks " +
        "keepSeconds=$keepSeconds maxColdMs=$maxColdMs activeMaxKiB=$activeMaxKiB " +
        "residentTicks=$residentTicks extensions=$extensions rechecks=$rechecks filtered=$filtered extra=$extra " +
        "$slowest bandCheck=${if (bandCheck) 1 else 0} bandRejected=$bandRejected " +
        "arenaDisabled=${if (noArena) 1 else 0} playbackHits=$playbackHits" +
        " onsetCheck=${if (onsetGate != null) 1 else 0} onsetTests=${onsetGate?.evaluated ?: 0}" +
        " onsetCandidates=$onsetCandidates onsetConfirmed=$onsetConfirmed" +
        (scoring?.let { " expectedSlots=${it.first} matchedSlots=${it.second}" } ?: "") + "\n"
}

internal fun scoreWakeSlots(expected: ByteArray, hitSlots: Set<Int>): Pair<Int, Int> {
    require(expected.isNotEmpty() && expected.all { it.toInt() in 0..1 })
    require(hitSlots.all { it in expected.indices })
    return expected.count { it.toInt() == 1 } to hitSlots.count { expected[it].toInt() == 1 }
}

private fun java.io.InputStream.readFully(bytes: ByteArray) {
    var n = 0
    while (n < bytes.size) {
        val chunk = read(bytes, n, bytes.size - n)
        require(chunk > 0)
        n += chunk
    }
}
