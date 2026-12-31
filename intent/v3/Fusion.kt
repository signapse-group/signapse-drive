package com.signapse.drive.intent

import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.exp
import org.json.JSONObject

/** Supervised fastText, word unigrams + hashed bigrams, no character features. */
class FastText(folder: File) {
    private val config = JSONObject(File(folder,"ft.json").readText())
    private fun strings(name: String) = config.getJSONArray(name).let { a ->
        List(a.length()) { a.getString(it) }
    }
    private val index = strings("words").withIndex().associate { it.value to it.index }
    private val labels = strings("labels")
    private val dim = config.getInt("dim")
    private val buckets = config.getInt("bucket")
    private val base = index.size + buckets
    private val weights = FloatArray((base+labels.size)*dim)
    init {
        val bytes=File(folder,"ft.f32").readBytes()
        require(bytes.size==4*weights.size)
        ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().get(weights)
    }

    // Matches Dictionary::hash, including signed UTF-8 bytes and signed int32 word hashes.
    private fun wordHash(word: String): Long {
        var hash = 0x811c9dc5.toInt()
        for (b in word.toByteArray()) hash = (hash xor b.toInt()) * 16777619
        return hash.toLong()
    }

    fun classify(words: List<String>): Candidate {
        val tokens=words+"</s>"
        val hidden=FloatArray(dim)
        var count=0
        fun add(id: Int) {
            for (j in hidden.indices) hidden[j]+=weights[id*dim+j]
            count++
        }
        tokens.forEach { word -> index[word]?.let { add(it) } }
        var prev=wordHash(tokens.first())
        for (i in 1 until tokens.size) {
            val hash=wordHash(tokens[i])
            val bucket=java.lang.Long.remainderUnsigned(prev*116049371L+hash,buckets.toLong())
            add(index.size+bucket.toInt())
            prev=hash
        }
        for (j in hidden.indices) hidden[j]*=1f/count
        val logits=DoubleArray(labels.size) { k ->
            var dot=0f
            for (j in hidden.indices) dot+=hidden[j]*weights[(base+k)*dim+j]
            dot.toDouble()
        }
        val k=logits.indices.maxBy { logits[it] }
        val peak=logits[k]
        val sum=logits.sumOf { exp(it-peak) }
        val second=logits.indices.filter { it!=k }.maxOf { logits[it] }
        return Candidate(labels[k], (1-exp(second-peak))/sum)
    }
}

// Margins use different scales. Disagreement routes are selected on dev only.
object Fusion {
    val weights = listOf(0.25,0.5,0.75,1.0,1.5,2.0)
    fun mixed(s:Candidate,f:Candidate,w:Double):Candidate {
        val a=s.gap*w
        if (s.label==f.label) return Candidate(s.label,maxOf(a,f.gap))
        return if (a>f.gap) Candidate(s.label,a-f.gap) else Candidate(f.label,f.gap-a)
    }
    fun route(s:Candidate,f:Candidate):Candidate =
        if (s.label!=f.label && f.gap<0.5 && s.gap>=0.4) s else f
}

class IntentV3(folder: File, private val weight: Double = .25) {
    private val svm = IntentVi(folder)
    private val ft = FastText(folder)

    fun evaluate(text: String): Pair<Candidate, Decision> {
        val words = tokenize(text)
        return combine(words, svm.classify(words), ft.classify(words), weight)
    }

    companion object {
        fun combine(words: List<String>, s: Candidate, f: Candidate, weight: Double): Pair<Candidate, Decision> {
            val raw = Fusion.mixed(s, f, weight)
            val decision = if (s.label == f.label) Policy.decide(words, raw, .4)
                else Decision(null, null, "disagreement")
            return raw to decision
        }
    }
}
