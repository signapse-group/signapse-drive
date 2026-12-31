package com.signapse.drive.lab

import io.kotest.assertions.throwables.shouldThrow
import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs

class WakePrefixTest : StringSpec({
    val fixture = FloatArray(18000) { (((it*101 + it*it*3) % 65536) - 32768)/32768f }
    "prefix analysis agrees with NumPy on an offset window" {
        val x = requireNotNull(WakePrefixModel.features(fixture, 1200))
        x.size shouldBe 1600
        (abs(x.sum() - 319.3441) < .01) shouldBe true
        (abs(x[0] - .06748254) < .00001) shouldBe true
        (abs(x[320] - .09330759) < .00001) shouldBe true
        (abs(x[1599] - .99230427) < .00001) shouldBe true
        WakePrefixModel.features(fixture, -1) shouldBe null
        WakePrefixModel.features(fixture, fixture.size - 10) shouldBe null
        WakePrefixModel.features(FloatArray(2048), 0) shouldBe null
    }
    "prefix weights and pooling match the offline inference without shipping a recording" {
        val file = File.createTempFile("prefix", ".f32")
        try {
            shouldThrow<IllegalArgumentException> { WakePrefixModel.read(file) }
            val data = ByteBuffer.allocate(WakePrefixModel.SIZE).order(ByteOrder.LITTLE_ENDIAN)
            repeat(WakePrefixModel.SIZE/4) { i ->
                data.putFloat(when {
                    i < 25 -> 0f
                    i < 50 -> 1f
                    else -> (i*17%101 - 50)*.001f
                })
            }
            file.writeBytes(data.array())
            val model = WakePrefixModel.read(file)
            (abs(model.score(fixture, 1200) - .3285095) < .00001) shouldBe true
            model.score(FloatArray(16000), 600) shouldBe 0.0
            file.writeBytes(data.putFloat(0, Float.NaN).array())
            shouldThrow<IllegalArgumentException> { WakePrefixModel.read(file) }
        } finally { file.delete() }
    }
})
