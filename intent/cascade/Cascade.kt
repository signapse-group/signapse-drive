package com.signapse.drive.intent

import java.io.File

/** Lab only. One instance per inference worker; no dispatch. */
class Cascade(folder: File, private val minGap: Double = .90) {
    private val fast = FastText(folder)
    private val svm by lazy { IntentVi(folder) }

    var route = ""
        private set

    fun evaluate(text: String): Pair<Candidate, Decision> {
        val words = tokenize(text)
        val f = fast.classify(words)
        if (f.gap >= minGap) {
            route = "fast"
            return f to Policy.decide(words, f, .4)
        }
        route = "both"
        return IntentV3.combine(words, svm.classify(words), f, .25)
    }
}
