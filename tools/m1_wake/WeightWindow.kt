package com.signapse.drive.lab

import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

// Single-owner file replay. Workers only exist while ASR is consuming audio.
// Drop clean model pages during a decode and at its end. The file remains
// memory-mapped, so the OS can fault the same verified bytes back on demand.
internal class WeightWindow {
    init { System.loadLibrary("wakewindow") }
    private external fun bindModel(): Int
    private external fun reclaim(): Int
    private external fun unbindModel(): Int

    var passes = 0
        private set
    var peakGapMs = 0L
        private set
    var binds = 0
        private set
    private var bound = false
    private var failure = false
    fun attach() {
        check(!bound)
        val result = bindModel()
        check(result == 1) { "No unique read-only VI mapping ($result)" }
        bound = true
        binds++
    }
    fun detach() {
        if (bound) check(unbindModel() == 0)
        bound = false
    }
    private fun drop() {
        if (reclaim() != 0) failure = true
        passes++
    }
    fun <T> usePages(block: () -> T): T {
        check(bound)
        val end = CountDownLatch(1)
        val worker = thread(name="LabWeightWindow") {
            var start = System.nanoTime()
            while (!end.await(6, TimeUnit.MILLISECONDS)) {
                drop()
                val now = System.nanoTime()
                peakGapMs = maxOf(peakGapMs,(now-start)/1000000)
                start = now
            }
        }
        try {
            return block()
        } finally {
            end.countDown()
            var interrupted = false
            while (worker.isAlive) {
                try { worker.join() } catch (_: InterruptedException) { interrupted = true }
            }
            if (interrupted) Thread.currentThread().interrupt()
            drop()
            check(!failure)
        }
    }
}
