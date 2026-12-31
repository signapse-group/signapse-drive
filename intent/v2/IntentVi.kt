package com.signapse.drive.intent

import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.text.Normalizer
import java.util.Locale
import kotlin.math.ln
import kotlin.math.sqrt
import org.json.JSONObject

data class Candidate(val label: String, val gap: Double)
data class Decision(val label: String?, val parameter: String?, val reason: String)

class IntentVi(folder: File) {
    private val config = JSONObject(File(folder, "svm.json").readText())
    private fun strings(name: String) = config.getJSONArray(name).let { a ->
        List(a.length()) { a.getString(it) }
    }
    private val labels = strings("labels")
    private val features = strings("features").withIndex().associate { it.value to it.index }
    private val n = features.size
    private val weights = FloatArray(n + labels.size * (n + 1))
    val threshold = config.optDouble("threshold", 0.0)

    init {
        val bytes = File(folder, "svm.f32").readBytes()
        require(bytes.size == weights.size * 4)
        ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().get(weights)
    }

    fun classify(words: List<String>): Candidate {
        val counts = mutableMapOf<Int, Int>()
        fun count(term: String) {
            features[term]?.let { counts[it] = (counts[it] ?: 0) + 1 }
        }
        words.forEachIndexed { i, w ->
            count(w)
            if (i > 0) count(words[i-1] + " " + w)
        }
        val values = counts.mapValues { (id, c) -> (1 + ln(c.toDouble())) * weights[id] }
        val length = sqrt(values.values.sumOf { it * it }).takeIf { it > 0 } ?: 1.0
        var best = Double.NEGATIVE_INFINITY
        var second = best
        var label = ""
        for (k in labels.indices) {
            val offset = n + labels.size + k*n
            val score = weights[n+k] + values.entries.sumOf { (i,v) -> v * weights[offset+i] } / length
            if (score > best) {
                second = best
                best = score
                label = labels[k]
            } else if (score > second) second = score
        }
        return Candidate(label, best - second)
    }
}

private val separators = Regex("[^\\p{L}\\p{N}\\p{M}]+")
fun tokenize(text: String) = Normalizer.normalize(text.lowercase(Locale.ROOT), Normalizer.Form.NFC)
    .split(separators).filter { it.isNotEmpty() }

// Numeric normalization independent of command wording.
private object Numbers {
    private val digits = "không một hai ba bốn năm sáu bảy tám chín".split(" ")
        .withIndex().associate { it.value to it.index } + mapOf("lăm" to 5, "mốt" to 1, "tư" to 4)
    fun normalize(words: List<String>): List<String>? {
        val result = mutableListOf<String>()
        var i = 0
        while (i < words.size) {
            val word = words[i++]
            val digit = digits[word]
            val next = words.getOrNull(i)
            val value = when {
                word == "một" && next == "nửa" -> { i++; 50 }
                word == "một" && next == "trăm" -> { i++; 100 }
                word == "mười" -> 10 + (digits[next]?.also { i++ } ?: 0)
                digit != null && digit >= 2 && next == "mươi" -> {
                    i++
                    10 * digit + (digits[words.getOrNull(i)]?.also { i++ } ?: 0)
                }
                else -> digit
            }
            result.add(value?.toString() ?: word)
        }
        return result.takeIf { tokens -> tokens.count { it.toIntOrNull() != null } == 1 }
    }
}

/** Viterbi decoding over trained token roles, conditioned on the model's label.
 * Unknown words can extend a single open entity, never the command itself.
 */
object Slots {
    private val emissions = mutableMapOf<String, MutableMap<String, Double>>()
    private val transitions = mutableMapOf<String, MutableMap<String, Double>>()
    private val pairs = mutableMapOf<String, MutableMap<String, Double>>()
    private val unsafe = mutableSetOf<String>()

    init {
        val riskRoles = mutableMapOf<String, MutableSet<String>>()
        val stream = requireNotNull(javaClass.getResourceAsStream("/drive-slots.weights"))
        stream.bufferedReader().useLines { rows ->
            rows.forEach { line ->
                val (type, from, to, score) = line.split(' ')
                val table = when (type) {
                    "E" -> emissions
                    "B" -> pairs
                    "T" -> transitions
                    else -> error(type)
                }
                table.getOrPut(from) { mutableMapOf() }[to] = score.toDouble()
                val family = from.substringBefore(':')
                if (type == "E" && family in Policy.safe) {
                    val roles = riskRoles.getOrPut(to) { mutableSetOf() }
                    roles.add(family)
                    if (from.last() in "BU" || roles.size > 1) unsafe.add(to)
                }
            }
        }
    }

    private data class Path(val score: Double, val tags: List<String>)

    private fun emission(tag: String, word: String): Double? {
        if (tag == "S_num") return if (word.toIntOrNull() != null) 0.0 else null
        emissions[tag]?.get(word)?.let { return it }
        if (tag !in openTags) return null
        // Unknown POI categories are open, but do not retype a known proper name.
        if (tag == "S_poi" && word in emissions.getValue("S_place")) return null
        if (word in unsafe || word in emissions.getValue("F")) return null
        return -9.0
    }

    fun infer(label: String, input: List<String>): Decision {
        fun block(reason: String) = Decision(null, null, reason)
        if (input.size !in 2..48 || label in Policy.safe) return block("non_action")
        val words = if (label in levels || label == "SEEK") {
            Numbers.normalize(input) ?: return block("missing_slot")
        } else input
        val labels = if (label == "SEEK") setOf("SEEK_BACK", "SEEK_FORWARD") else setOf(label)
        val allowed = labels.flatMap { slots[it].orEmpty() }.toSet()
        var paths = mapOf("^" to Path(0.0, emptyList()))
        for (word in words) {
            val next = mutableMapOf<String, Path>()
            for ((last, prior) in paths) {
                for ((tag, cost) in transitions[last].orEmpty()) {
                    if (tag != "F" && tag !in allowed && tag.substringBefore(':') !in labels) continue
                    val score = prior.score + cost + (emission(tag, word) ?: continue)
                    if (score > (next[tag]?.score ?: Double.NEGATIVE_INFINITY)) {
                        next[tag] = Path(score, prior.tags + tag)
                    }
                }
            }
            if (next.isEmpty()) return block("unsupported")
            paths = next
        }
        val best = paths.mapNotNull { (last, path) ->
            transitions[last]?.get("$")?.let { Path(path.score + it, path.tags) }
        }.maxByOrNull { it.score } ?: return block("incomplete")
        val command = best.tags.map { it.substringBefore(':') }.filter { it in labels }.distinct()
        if (command.size != 1) return block("ambiguous")
        // Require local word-order evidence as well as single-token emissions.
        val adjacent = (1 until words.size).filter { i ->
            ':' in best.tags[i-1] && ':' in best.tags[i]
        }
        val observed = pairs[command.single()].orEmpty()
        val localSupport = adjacent.map { i -> observed[words[i-1] + "_" + words[i]] ?: -12.0 }
        if (localSupport.isNotEmpty() && localSupport.average() < -8.0) return block("ambiguous")
        val span = words.indices.filter { best.tags[it] in allowed }
        if (span.isEmpty()) {
            if (label in slots && label !in setOf("PLAY_MUSIC", "PLAY_VIDEO")) return block("missing_slot")
            return Decision(label, null, "candidate")
        }
        val tag = best.tags[span.first()]
        if (span.last() - span.first() + 1 != span.size || span.any { best.tags[it] != tag })
            return block("ambiguous")
        val entity = span.map { words[it] }
        if (tag == "S_num") {
            val n = entity.singleOrNull()?.toIntOrNull() ?: return block("ambiguous")
            val value = when {
                label in levels && n in 0..100 -> n.toString()
                label == "SEEK" && n in 1..3600 ->
                    (if (command.single() == "SEEK_BACK") "-" else "+") + n + "s"
                else -> return block("invalid_level")
            }
            return Decision(label, value, "candidate")
        }
        // A single unseen syllable after a known location may be a truncated name.
        if (tag == "S_place" && entity.takeLastWhile { it !in emissions.getValue(tag) }.size == 1)
            return block("ambiguous")
        val parameter = entity.joinToString(" ")
        return Decision(label, parameter, "candidate")
    }

    private val openTags = setOf("S_place", "S_app", "S_song", "S_artist", "S_topic", "S_poi")
    private val levels = setOf("SET_VOLUME", "SET_BRIGHTNESS")
    private val slots = mapOf(
        "OPEN_APP" to setOf("S_app"), "CLOSE_APP" to setOf("S_app"), "SWITCH_APP" to setOf("S_app"),
        "NAVIGATE" to setOf("S_place"), "SEARCH_PLACE" to setOf("S_poi"),
        "PLAY_MUSIC" to setOf("S_artist", "S_song"), "PLAY_VIDEO" to setOf("S_topic"),
        "SET_VOLUME" to setOf("S_num"), "SET_BRIGHTNESS" to setOf("S_num"),
        "SEEK" to setOf("S_num"), "SEEK_BACK" to setOf("S_num"), "SEEK_FORWARD" to setOf("S_num")
    )
}

object Policy {
    val safe = setOf("NEGATE", "CANCEL", "OUT_OF_SCOPE")
    fun decide(words: List<String>, raw: Candidate, threshold: Double): Decision {
        if (!raw.gap.isFinite() || raw.gap < threshold) return Decision(null, null, "low_margin")
        return Slots.infer(raw.label, words)
    }
}
