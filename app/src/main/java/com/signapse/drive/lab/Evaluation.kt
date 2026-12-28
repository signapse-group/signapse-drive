package com.signapse.drive.lab

import com.k2fsa.sherpa.onnx.OfflineRecognizer
import android.os.Debug
import android.os.Process
import android.os.SystemClock.elapsedRealtime
import java.io.File
import java.text.Normalizer
import java.util.zip.ZipFile

enum class Profile(val beam: Boolean, val lead: Boolean) {
    BASE(false, false), PAD(false, true), BEAM(true, true);

    fun prepare(samples: FloatArray): FloatArray =
        if (lead && samples.size <= 32000) FloatArray(3200) + samples else samples
}

fun normalizedWords(text: String) = Normalizer.normalize(text, Normalizer.Form.NFC)
    .lowercase().split(Regex("[^\\p{L}\\p{M}\\p{N}]+")).filter { it.isNotEmpty() }

fun <T> edits(reference: List<T>, hypothesis: List<T>): Int {
    val row = IntArray(hypothesis.size+1) { it }
    for ((i, token) in reference.withIndex()) {
        var diagonal = row[0]
        row[0] = i+1
        for (j in hypothesis.indices) {
            val old = row[j+1]
            row[j+1] = minOf(old+1, row[j]+1, diagonal + if (token == hypothesis[j]) 0 else 1)
            diagonal = old
        }
    }
    return row.last()
}

fun evaluate(recognizer: OfflineRecognizer, zip: File, profile: Profile): String = buildString {
    ZipFile(zip).use { batch ->
        fun read(name: String, limit: Long): ByteArray {
            val entry = requireNotNull(batch.getEntry(name))
            require(entry.size in 1..limit)
            return batch.getInputStream(entry).use { it.readBytes() }
        }
        require(batch.size() in 2..200 && batch.size()%2 == 0)
        repeat(batch.size()/2) { id ->
            val raw = pcm(read("$id.wav", 384044))
            val reference = normalizedWords(read("$id.ref", 4096).decodeToString())
            require(reference.isNotEmpty())
            val cpu = Process.getElapsedCpuTime()
            val start = elapsedRealtime()
            val samples = profile.prepare(raw)
            val stream = recognizer.createStream()
            val text = try {
                stream.acceptWaveform(samples, 16000)
                recognizer.decode(stream)
                recognizer.getResult(stream).text
            } finally {
                stream.release()
            }
            val wall = elapsedRealtime()-start
            val used = Process.getElapsedCpuTime()-cpu
            val actual = normalizedWords(text)
            val chars = reference.joinToString("").toList()
            val charErrors = edits(chars, actual.joinToString("").toList())
            val truth = classify(reference.joinToString(" "))
            val predicted = classify(text)
            appendLine("id=$id durationMs=${raw.size/16} decodeMs=$wall cpuMs=$used " +
                "pssKiB=${Debug.getPss()} words=${reference.size} errors=${edits(reference, actual)} " +
                "chars=${chars.size} charErrors=$charErrors empty=${actual.isEmpty()} " +
                "positive=${truth != Action.REJECT} match=${truth == predicted}")
        }
    }
}
