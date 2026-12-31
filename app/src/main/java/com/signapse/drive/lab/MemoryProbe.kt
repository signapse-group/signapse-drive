package com.signapse.drive.lab

import android.os.Debug
import android.os.SystemClock.elapsedRealtime
import kotlin.concurrent.thread

// Diagnostic runs only. The sampler itself costs CPU, so never use these timings
// for the latency comparison. Retain maxima only, not a per-utterance trace.
internal class MemoryProbe {
    @Volatile private var complete = false
    @Volatile private var ready = false

    fun loaded() { ready = true }

    fun measure(stream: Boolean, replay: () -> String): String {
        var samples = 0
        var setup = 0L
        var active = 0L
        var native = 0L
        var previous = elapsedRealtime()
        var largestGap = 0L
        val worker = thread(name = "LabPss") {
            while (!complete) {
                val running = ready || stream
                val pss = Debug.getPss()
                val now = elapsedRealtime()
                largestGap = maxOf(largestGap, now - previous)
                previous = now
                native = maxOf(native, Debug.getNativeHeapAllocatedSize()/1024)
                if (running) active = maxOf(active, pss) else setup = maxOf(setup, pss)
                samples++
                Thread.sleep(20)
            }
        }
        val report = try { replay() } finally {
            complete = true
            worker.join()
        }
        check(samples > 0 && active > 0 && (stream || setup > 0))
        largestGap = maxOf(largestGap, elapsedRealtime() - previous)
        val metrics = " traceSamples=$samples traceSetupKiB=$setup traceActiveKiB=$active " +
            "traceNativeKiB=$native traceGapMs=$largestGap"
        // The stream's model loads are lazy and included in the active interval.
        return if (stream) report.trimEnd() + metrics + "\n" else
            report.substringBefore('\n') + metrics + "\n" + report.substringAfter('\n')
    }
}
