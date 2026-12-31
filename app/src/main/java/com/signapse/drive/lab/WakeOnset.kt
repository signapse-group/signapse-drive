package com.signapse.drive.lab

// Compensate for uncertain VAD timing only in the proposal. The ASR window
// retains its original onset and all preceding context on both passes.
internal fun proposeWake(audio: FloatArray, onset: Int, score: (FloatArray, Int) -> Double): Boolean {
    if (onset !in audio.indices) return false
    for (shift in intArrayOf(0, -1280, 1280, 2560)) {
        val at = onset + shift
        if (at in audio.indices && score(audio, at) in .98..1.0) return true
    }
    return false
}

/**
 * Convert the 10 ms stream to Silero's 512-sample frames without dropping remainders.
 * A rising edge proposes just one bounded prefix. Never publish a label here.
 */
internal class WakeOnset(
    private val speech: (FloatArray) -> Boolean,
    private val resetVad: () -> Unit,
    private val score: (FloatArray, Int) -> Double
) {
    private val frame = FloatArray(512)
    private var used = 0
    private var active = false
    private var epoch = -1
    private var pending = -1
    var evaluated = 0
        private set

    fun reset() {
        resetVad()
        used = 0
        active = false
        pending = -1
        epoch = -1
        frame.fill(0f)
    }

    // "ring" consists of two identical halves. The latest 160 samples start at offset.
    fun advance(ring: FloatArray, offset: Int, tick: Int): Int {
        val first = tick*160
        if (epoch < 0) epoch = first
        var i = 0
        while (i < 160) {
            val n = minOf(frame.size-used, 160-i)
            ring.copyInto(frame, used, offset+i, offset+i+n)
            used += n
            i += n
            if (used == frame.size) {
                val detected = speech(frame)
                if (detected && !active && pending < 0) {
                    // Same two-frame pre-roll and 150 ms speech duration as Sherpa 1.13.8.
                    pending = maxOf(epoch, first+i-2*frame.size-2400)
                }
                active = detected
                used = 0
            }
        }
        val end = first+160
        if (pending < 0 || end-pending < 18000) return -1
        val start = pending
        pending = -1
        val half = ring.size/2
        val size = minOf(half, end-maxOf(epoch, start-1920))
        val onset = start - (end-size)
        if (onset < 0) return -1
        val last = offset + half + 160
        val context = ring.copyOfRange(last-size, last)
        evaluated++
        val matched = try { proposeWake(context, onset, score) } finally { context.fill(0f) }
        return if (matched) start/160 else -1
    }
}
