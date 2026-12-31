package com.signapse.drive.lab

import com.k2fsa.sherpa.onnx.OfflineRecognizer
import android.os.Debug
import android.os.Process
import android.os.SystemClock.elapsedRealtime
import java.io.File
import java.text.Normalizer
import java.util.zip.ZipFile

enum class Profile(val beam: Boolean, private val leadMs: Int) {
    BASE(false, 0), PAD(false, 200), BEAM(true, 200), PAD100(false, 100),
    BEAM16(true, 100), MUSIC(true, 100), GUARDED(true, 100), RECHECK(true, 100),
    AUDIO(false, 0), VERIFY(false, 0), STREAM(false, 0), SPECTRAL(false, 0), ONSET(false, 0),
    STABLE(true, 100), ALIGN300(true, 300), COMPACT(true, 100), REPEAT(true, 100),
    PREFIX(true, 100), BACKGROUND(true, 100);

    val guarded get() = this == GUARDED || this == RECHECK
    val stream get() = this == STREAM || this == SPECTRAL || this == ONSET
    val repeats get() = this == REPEAT || this == BACKGROUND
    val compact get() = this == COMPACT || repeats || this == PREFIX
    val stable get() = this == STABLE || this == ALIGN300 || compact

    fun prepare(samples: FloatArray): FloatArray =
        if (leadMs > 0 && samples.size <= (if (this == ALIGN300) 80000 else 32000)) {
            FloatArray(samples.size + leadMs * 16).also { samples.copyInto(it, leadMs * 16) }
        } else samples
}

private val blockers = setOf("đừng", "không", "chưa", "khỏi", "chẳng", "chớ", "thôi", "hủy", "huỷ")

private val pausePhrase = listOf("tắt", "nhạc")
private val competingWords = setOf("tắc", "tác", "tập", "tìm", "tải", "thích", "tăng", "thử", "tiếp",
    "nhà", "nhạt", "nhất", "nhật", "nhắc", "nhãn")

private val ambiguousPause = listOf("dừng", "nhạc")
private val otherMusic = setOf("rừng", "dùng", "mở", "tắt", "nghe", "phát", "bật", "chuyển")

// An uncertain short utterance can supply a clarification, never an action.
// No hints, word replacements, VAD crops or gain changes. Keep both copies intact.
internal fun clarifyPause(raw: FloatArray, views: List<List<String>>,
                          decode: (FloatArray) -> List<String>): List<String>? {
    if (raw.size !in 3200..32000 || views.isEmpty() || views.first() == ambiguousPause) return null
    if (!views.all { words ->
            words.size in 1..2 && (words.last() == "nhạc" ||
                (words.first() == "dừng" && (words.size == 1 || words.last().startsWith("nh")))) &&
                words.none { it in blockers || it in competingWords || it in otherMusic }
        }) return null
    val input = FloatArray(3200 + 2*raw.size)
    raw.copyInto(input, 3200)
    raw.copyInto(input, 3200 + raw.size)
    val result = try { decode(input) } finally { input.fill(0f) }
    return if (result == ambiguousPause + ambiguousPause) ambiguousPause else null
}

// Eligibility is not a text correction. A single counterexample (including an
// explicit rival) prevents any further attempt. No wake prefix or ASR hints.
internal fun mayRecheckPause(words: List<String>) =
    words.size == 2 && words.none { it in blockers || it in competingWords } &&
        words[0].startsWith("t") && words[1].startsWith("nh") &&
        (words[0] == "tắt" || words[1] == "nhạc")

// Only exact, complete outputs from unhinted replays may supply the text.
// The second view always contains the full original audio. Bound each
// inference to five seconds even if the input contains long pauses.
internal fun repeatPause(
    raw: FloatArray, originals: List<List<String>>, decode: (FloatArray) -> List<String>
): List<String>? {
    if (originals.size < 2 || !originals.all(::mayRecheckPause) || originals.all { it == pausePhrase }) return null
    val speech = shortSpeech(raw) ?: return null
    val observed = pausePhrase in originals
    if (speech.size > 38400 || (!observed && (raw.size > 38400 || speech.size == raw.size))) return null
    fun repeat(samples: FloatArray): List<String> {
        val input = FloatArray(3200 + 2*samples.size)
        samples.copyInto(input, 3200)
        samples.copyInto(input, 3200 + samples.size)
        return try { decode(input) } finally { input.fill(0f) }
    }
    val words = repeat(speech)
    if (words != pausePhrase + pausePhrase) return null
    if (!observed && repeat(raw) != words) return null
    return words.take(2)
}

/** Only whole, unhinted recognitions are eligible. A competing verb or negation vetoes the vote. */
internal fun stablePair(first: List<String>, retry: (Int) -> List<String>): List<String>? {
    require(first.size == 2)
    if (first.any { it in blockers } || first == listOf("dừng", "nhạc")) return null
    val second = retry(200)
    if (first == second) return first
    if (second.size != 2 || second.any { it in blockers } || second == listOf("dừng", "nhạc")) return null
    // A third pass is restricted to uncertainty on the first syllable of a short music request.
    // This checks consistency only. Never substitute an approximate word in the transcript.
    if (first.last() != "nhạc" || first.last() != second.last() ||
        first.first().firstOrNull() != second.first().firstOrNull()) return null
    val third = retry(40)
    return if (third == first || third == second) third else null
}

fun retryMusic(text: String, samples: Int, alternate: () -> String): Boolean {
    if (samples !in 1..32000 || classify(text) != Action.REJECT) return false
    val words = normalizedWords(text)
    if (words.size == 2) return words.none { it in blockers }
    // A hint must not supply an entire missing verb. Seek two-word evidence
    // without hints first, and require the same noun on both passes.
    if (words != listOf("nhạc")) return false
    val other = alternate()
    if (classify(other) != Action.REJECT) return false
    val check = normalizedWords(other)
    return check.size == 2 && check.last() == "nhạc" && check.first() !in blockers
}

// Keep negative alternatives in the search graph. Never map a near match to an action.
private const val hints = "DỪNG NHẠC/MỞ NHẠC/ĐỪNG DỪNG NHẠC/ĐỪNG MỞ NHẠC/KHÔNG DỪNG NHẠC/DÙNG NHẠC"

class Decision(val text: String, val confirm: Boolean) {
    val candidate = classify(text)
    val action = if (confirm) Action.REJECT else candidate
}

fun decide(text: String, profile: Profile, hinted: Boolean = false): Decision {
    val confirm = profile.guarded &&
        (hinted || normalizedWords(text) == listOf("dừng", "nhạc"))
    return Decision(text, confirm)
}

// Only used for a second opinion in RECHECK. The first RECHECK pass keeps the entire recording.
fun shortSpeech(raw: FloatArray): FloatArray? {
    if (raw.size !in 1..80000) return null
    val first = raw.indexOfFirst { kotlin.math.abs(it) > 0.005f }
    if (first < 0) return null
    val last = raw.indexOfLast { kotlin.math.abs(it) > 0.005f }
    if (last - first >= 32000) return null
    val start = maxOf(0, first - 2400)
    val end = minOf(raw.size, last + 3201)
    return if (start == 0 && end == raw.size) raw else raw.copyOfRange(start, end)
}

fun recheckOff(first: String, suggested: String, retry: (Int) -> String): Boolean {
    val words = normalizedWords(first)
    if (words.size != 2 || words.any { it in blockers } || !words.first().startsWith("t") ||
        !words.last().startsWith("nh") || classify(first) != Action.REJECT ||
        normalizedWords(suggested) != listOf("tắt", "nhạc")) return false
    for (padMs in listOf(40, 150)) {
        val other = retry(padMs)
        val tokens = normalizedWords(other)
        if (tokens == listOf("tắt", "nhạc")) return true
        if (tokens.size > 2 || tokens.any { it in blockers } || classify(other) != Action.REJECT) return false
    }
    return false
}

fun recognize(recognizer: OfflineRecognizer, raw: FloatArray, profile: Profile): Decision {
    val samples = profile.prepare(raw)
    val phrases = if (profile.guarded) "$hints/TẮT NHẠC/ĐỪNG TẮT NHẠC/KHÔNG TẮT NHẠC" else hints
    fun decode(biased: Boolean, input: FloatArray = samples): String {
        val stream = if (biased) recognizer.createStream(phrases) else recognizer.createStream()
        return try {
            stream.acceptWaveform(input, 16000)
            recognizer.decode(stream)
            recognizer.getResult(stream).text
        } finally {
            stream.release()
        }
    }
    val first = decode(false)
    val direct = decide(first, profile)
    if (profile != Profile.MUSIC && !profile.guarded) return direct
    if (direct.candidate != Action.REJECT) return direct
    val speech = if (profile == Profile.RECHECK) shortSpeech(raw) ?: return direct else raw
    if (!retryMusic(first, speech.size) { decode(false, Profile.PAD.prepare(speech)) }) return direct
    val second = decode(true)
    if (profile == Profile.RECHECK && recheckOff(first, second) { pad ->
            val offset = pad * 16
            val padded = FloatArray(speech.size + offset)
            speech.copyInto(padded, offset)
            decode(false, padded)
        }) return decide(second, profile)
    return when (classify(second)) {
        Action.STOP, Action.MUSIC -> decide(second, profile, hinted = true)
        else -> direct
    }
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

internal fun forEachClip(zip: File, consume: (Int, FloatArray, List<String>) -> Unit) {
    ZipFile(zip).use { batch ->
        fun read(name: String, limit: Long): ByteArray {
            val entry = requireNotNull(batch.getEntry(name))
            require(entry.size in 1..limit)
            // A ZipEntry already declares its length. Avoid growing an intermediate
            // ByteArrayOutputStream and then copying the entire WAV again.
            val data = ByteArray(entry.size.toInt())
            java.io.DataInputStream(batch.getInputStream(entry)).use {
                it.readFully(data)
                require(it.read() == -1)
            }
            return data
        }
        require(batch.size() in 2..200 && batch.size()%2 == 0)
        repeat(batch.size()/2) { id ->
            val raw = pcm(read("$id.wav", 384044))
            val reference = normalizedWords(read("$id.ref", 4096).decodeToString())
            require(reference.isNotEmpty())
            consume(id, raw, reference)
        }
    }
}

fun evaluate(recognizer: OfflineRecognizer, zip: File, profile: Profile): String = buildString {
    forEachClip(zip) { id, raw, reference ->
        val cpu = Process.getElapsedCpuTime()
        val start = elapsedRealtime()
        val result = recognize(recognizer, raw, profile)
        val wall = elapsedRealtime()-start
        val used = Process.getElapsedCpuTime()-cpu
        val actual = normalizedWords(result.text)
        val chars = reference.joinToString("").toList()
        val charErrors = edits(chars, actual.joinToString("").toList())
        val truth = classify(reference.joinToString(" "))
        val predicted = result.action
        appendLine("id=$id durationMs=${raw.size/16} decodeMs=$wall cpuMs=$used " +
            "pssKiB=${Debug.getPss()} words=${reference.size} errors=${edits(reference, actual)} " +
            "chars=${chars.size} charErrors=$charErrors empty=${actual.isEmpty()} " +
            "confirm=${result.confirm} candidateMatch=${truth == result.candidate} " +
            "accepted=${predicted != Action.REJECT} positive=${truth != Action.REJECT} match=${truth == predicted}")
    }
}
