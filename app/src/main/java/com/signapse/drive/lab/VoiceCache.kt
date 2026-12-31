package com.signapse.drive.lab

import java.util.concurrent.ScheduledThreadPoolExecutor
import java.util.concurrent.TimeUnit

/**
 * Owns a single verified model bundle. Only the loader may construct it; neither
 * file paths nor checksum results survive eviction. No audio belongs in the cache.
 */
internal class VoiceCache<T : AutoCloseable>(
    private val idleMillis: Long,
    private val create: () -> T
) : AutoCloseable {
    constructor(create: () -> T) : this(60_000L, create)

    private val timer = ScheduledThreadPoolExecutor(1) { task ->
        Thread(task, "DriveVoiceRelease").apply { isDaemon = true }
    }.apply {
        removeOnCancelPolicy = true
        // Cancel expiry explicitly, but let queued native releases finish on shutdown.
    }
    private var idle: T? = null
    private var expiry: java.util.concurrent.ScheduledFuture<*>? = null
    private var busy = false
    private var discardAfterUse = false
    private var closed = false
    private var generation = 0L

    fun <R> useEngine(block: (T) -> R): R {
        val cached = synchronized(this) {
            check(!closed && !busy) { "Voice engine unavailable" }
            busy = true
            discardAfterUse = false
            generation++
            expiry?.cancel(false)
            expiry = null
            idle.also { idle = null }
        }
        var owned: T? = null
        var success = false
        try {
            val engine = cached ?: create()
            owned = engine
            synchronized(this) { check(!closed) { "Voice engine closed" } }
            val result = block(engine)
            success = true
            return result
        } finally {
            synchronized(this) {
                busy = false
                if (!closed && !discardAfterUse && success) {
                    idle = owned
                    owned = null
                    val token = generation
                    expiry = timer.schedule({ expire(token) }, idleMillis, TimeUnit.MILLISECONDS)
                }
            }
            // Failed inference or shutdown while loading: release on the caller's worker.
            owned?.close()
        }
    }

    private fun expire(token: Long) {
        val old = synchronized(this) {
            if (token != generation) return
            expiry = null
            idle.also { idle = null }
        }
        old?.close()
    }

    // Android may request a trim on the UI thread, even during inference.
    // Release idle models off-thread. An active worker returns its own lease.
    @Synchronized fun trim() {
        if (closed) return
        discardAfterUse = true
        generation++
        expiry?.cancel(false)
        expiry = null
        idle?.let { engine -> timer.execute { engine.close() } }
        idle = null
    }

    @Synchronized override fun close() {
        if (closed) return
        trim()
        closed = true
        timer.shutdown()
    }
}
