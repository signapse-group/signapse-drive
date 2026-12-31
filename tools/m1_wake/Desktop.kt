package com.signapse.drive.lab

import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder

// Desktop adapter only. VAD and ASR run in the same one-thread Lab Python worker.
// Send waveforms via anonymous pipes. No transcripts, labels or files are sent back.
private val source = DataInputStream(System.`in`.buffered())
private val sink = DataOutputStream(System.out.buffered())

private fun request(kind: Int, samples: FloatArray): Int {
    sink.writeInt(kind)
    sink.writeInt(samples.size)
    val bytes = ByteBuffer.allocate(4*samples.size).order(ByteOrder.LITTLE_ENDIAN)
    bytes.asFloatBuffer().put(samples)
    sink.write(bytes.array())
    sink.flush()
    return source.readUnsignedByte()
}

internal class OfflineRecognizer { fun release() {} }
internal class LoadSample {
    val wall = 0L
    fun since(other: LoadSample, name: String) = ""
}
internal object Debug { fun getPss() = 0L }
internal object Process { fun getElapsedCpuTime() = 0L }
internal data class Decode(val words: List<String>, val cpuUs: Long)

internal fun transcribe(recognizer: OfflineRecognizer, input: FloatArray): Decode {
    val n = request(1, input)
    return Decode(listOf("trợ", "lý", "ơi", "+").take(n), 0L)
}

private fun parity(lab: File) {
    val detector = HybridWake(File(lab, "research-wake-v2/temporal.f32"))
    val field = detector.javaClass.getDeclaredField("scores").apply { isAccessible = true }
    val scores = field.get(detector) as DoubleArray
    val half = 330*160
    val ring = FloatArray(2*half)
    val bytes = ByteArray(320)
    val buf = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
    java.util.zip.ZipFile(File(lab, "stream/humandev.zip")).use { zip ->
        zip.getInputStream(zip.getEntry("audio.pcm")).use { stream ->
            val audio = DataInputStream(stream.buffered())
            repeat(64000) { tick ->
                audio.readFully(bytes)
                val offset = tick*160 % half
                for (i in 0 until 160) {
                    val value = buf.getShort(2*i)/32768f
                    ring[offset+i] = value
                    ring[half+offset+i] = value
                }
                detector.advance(ring, offset, tick)
                if (tick >= 129 && (tick-129) % 8 == 0) sink.writeDouble(scores.last())
            }
        }
    }
    sink.flush()
}
fun main(args: Array<String>) {
    val lab = File(args[0])
    if (args[1] == "parity") return parity(lab)
    val prefix = WakePrefixModel.read(File(lab, "prefix/wake-prefix.f32"))
    val onset = WakeOnset({ request(2, it) == 1 }, { request(3, FloatArray(0)) }, prefix::score)
    val report = runWakeStream(File(lab, "stream/${args[1]}.zip"), 5, true, true, onset) { OfflineRecognizer() }
    sink.writeInt(0)
    sink.writeBytes(report)
    sink.flush()
}
