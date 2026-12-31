package com.signapse.drive.lab

import io.kotest.assertions.throwables.shouldThrow
import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe
import java.util.concurrent.CancellationException
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

private class FakeVoiceEngine : AutoCloseable {
    val releases = AtomicInteger()
    private val released = CountDownLatch(1)

    override fun close() {
        releases.incrementAndGet()
        released.countDown()
    }

    fun awaitRelease() {
        released.await(5, TimeUnit.SECONDS) shouldBe true
        releases.get() shouldBe 1
    }
}

class VoiceCacheTest : StringSpec({
    "warm sessions share one model and shutdown releases it once" {
        val cache = VoiceCache { FakeVoiceEngine() }
        val first = cache.useEngine { it }
        cache.useEngine { it } shouldBe first
        first.releases.get() shouldBe 0
        cache.close()
        cache.close()
        first.awaitRelease()
        shouldThrow<IllegalStateException> { cache.useEngine { Unit } }
    }
    "idle expiry forces a fresh load" {
        VoiceCache(0) { FakeVoiceEngine() }.use { cache ->
            val first = cache.useEngine { it }
            first.awaitRelease()
            cache.useEngine { it === first } shouldBe false
        }
    }
    "a failed load and cancelled inference allow a clean retry" {
        var attempts = 0
        VoiceCache {
            if (++attempts == 1) error("load failed")
            FakeVoiceEngine()
        }.use { cache ->
            shouldThrow<IllegalStateException> { cache.useEngine { Unit } }
            val first = cache.useEngine { it }
            shouldThrow<CancellationException> {
                cache.useEngine<Unit> { throw CancellationException() }
            }
            first.awaitRelease()
            cache.useEngine { it === first } shouldBe false
            attempts shouldBe 3
        }
    }
    "memory pressure evicts idle models and waits for active inference to finish" {
        VoiceCache { FakeVoiceEngine() }.use { cache ->
            val first = cache.useEngine { it }
            cache.trim()
            first.awaitRelease()
            val second = cache.useEngine { engine ->
                cache.trim()
                engine.releases.get() shouldBe 0
                engine
            }
            second.awaitRelease()
            cache.useEngine { it === second } shouldBe false
        }
    }
    "shutdown during a load skips inference and releases the new model" {
        val engine = FakeVoiceEngine()
        lateinit var cache: VoiceCache<FakeVoiceEngine>
        cache = VoiceCache { cache.close(); engine }
        var called = false
        shouldThrow<IllegalStateException> { cache.useEngine { called = true } }
        called shouldBe false
        engine.awaitRelease()
    }
    "overlapping leases are refused and shutdown cannot release a borrowed model" {
        val cache = VoiceCache { FakeVoiceEngine() }
        val first = cache.useEngine { engine ->
            shouldThrow<IllegalStateException> { cache.useEngine { Unit } }
            cache.close()
            engine.releases.get() shouldBe 0
            engine
        }
        first.awaitRelease()
    }
})
