package com.signapse.drive.lab

import com.signapse.drive.intent.Decision as IntentDecision
import com.signapse.drive.intent.Evidence

enum class Route { FILE, WAKE, MIC }
internal enum class SpeechState { READY, NO_SPEECH, INCOMPLETE, REJECT, CONFIRM }
internal enum class Outcome { ACCEPT, REJECT, CONFIRM, CANCELLED, EXPIRED, STALE }

// Intentionally no toString containing the utterance or its parameters.
internal class SpeechResult(val id: Long, val source: Route, val state: SpeechState, val text: String)
internal class Verdict(val outcome: Outcome, val label: String? = null, val parameter: String? = null)

// The evidence gate may only veto a candidate. It cannot repair a label or supply a slot.
internal fun checkEvidence(text: String, result: IntentDecision, verify: () -> Boolean): IntentDecision {
    if (result.reason != "candidate" || result.label == null) return result
    if (result.label == "PAUSE") {
        val words = normalizedWords(text)
        if (words.size == 2 && !acousticCoverage(1, words))
            return IntentDecision(null, null, "acoustic_uncertain")
    }
    if (!Evidence.supports(text, result)) return IntentDecision(null, null, "unsupported")
    return if (verify()) result else IntentDecision(null, null, "disagreement")
}

// A weak background match needs support even to ask. Never upgrade a decision.
internal fun corroborateMusic(score: Double, background: Boolean, primary: () -> Double): Double =
    if (background && score >= .2 && score < .8 && primary() !in .2..1.0) 0.0 else score

// The acoustic model never supplies text, label or parameter. Its score is not a calibrated probability.
internal fun checkMusic(words: List<String>, decision: IntentDecision, support: (Int) -> Double?): IntentDecision {
    if (decision.reason != "candidate" || decision.label == null) return decision
    if (words.size != 2 || decision.label !in setOf("PLAY_MUSIC", "PAUSE")) return decision
    // Require coverage for every short play/pause candidate. The verifier knows only
    // two phrases. An alternative verb cannot silently bypass the acoustic check.
    val index = if (decision.label == "PLAY_MUSIC") 0 else 1
    if (!acousticCoverage(index, words)) return IntentDecision(null, null, "acoustic_uncertain")
    val score = support(index) ?: return IntentDecision(null, null, "acoustic_uncertain")
    return when {
        score in .8..1.0 -> decision
        score in .2..1.0 -> IntentDecision(null, null, "acoustic_uncertain")
        else -> IntentDecision(null, null, "acoustic_veto")
    }
}

// One simulated action at most. The recognizer and the intent model share no session state.
internal class LabSession(private val id: Long, private val source: Route, private val expires: Long) {
    private var cancelled = false
    private var claimed = false

    @Synchronized fun cancel() { cancelled = true }

    private fun status(now: Long): Outcome? = when {
        cancelled -> Outcome.CANCELLED
        now >= expires -> Outcome.EXPIRED
        else -> null
    }

    fun resolve(input: SpeechResult, clock: () -> Long, infer: (String) -> IntentDecision): Verdict {
        synchronized(this) {
            if (input.id != id || input.source != source || claimed) return Verdict(Outcome.STALE)
            status(clock())?.let { return Verdict(it) }
            // Claim before leaving the lock. A duplicated callback cannot start a second inference.
            claimed = true
            if (input.state != SpeechState.READY || input.text.isBlank()) {
                return Verdict(if (input.state == SpeechState.CONFIRM) Outcome.CONFIRM else Outcome.REJECT)
            }
        }
        val result = infer(input.text)
        synchronized(this) {
            status(clock())?.let { return Verdict(it) }
            if (result.reason in setOf("ambiguous", "missing_slot", "disagreement", "acoustic_uncertain")) {
                return Verdict(Outcome.CONFIRM)
            }
            if (result.reason != "candidate" || result.label == null ||
                result.label in setOf("CANCEL", "NEGATE", "OUT_OF_SCOPE")) return Verdict(Outcome.REJECT)
            return Verdict(Outcome.ACCEPT, result.label, result.parameter)
        }
    }
}
