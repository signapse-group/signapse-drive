package com.signapse.drive.lab

import android.content.Context

internal class Delivery(val sent: Boolean, val message: String, val observed: Boolean = false)

// Owned by the main looper. Even a rejected final closes the turn.
internal class FinalGate(private val active: () -> Boolean) {
    private var consumed = false
    fun claim(verdict: Verdict): Boolean {
        if (consumed) return false
        consumed = true
        if (!active() || verdict.outcome != Outcome.ACCEPT) return false
        return when (verdict.label) {
            "NAVIGATE", "SEARCH_PLACE", "OPEN_APP", "SEARCH_MUSIC" -> !verdict.parameter.isNullOrBlank()
            "PAUSE", "NEXT", "PREVIOUS", "NAVIGATE_HOME" -> verdict.parameter == null
            "PLAY_MUSIC" -> verdict.parameter == null || verdict.parameter.isNotBlank()
            else -> false
        }
    }
}

internal fun dispatch(context: Context, verdict: Verdict, mock: Boolean, active: () -> Boolean,
                      complete: (Delivery) -> Unit) {
    when (verdict.label) {
        "PLAY_MUSIC", "SEARCH_MUSIC", "PAUSE", "NEXT", "PREVIOUS" ->
            mediaAction(context, verdict, mock, active, complete)
        else -> complete(mapsAction(context, verdict, mock, active))
    }
}
