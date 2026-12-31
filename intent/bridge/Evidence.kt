package com.signapse.drive.intent

/** Validate a candidate against the full learned span. Never supply a replacement. */
object Evidence {
    private val supported = setOf(
        "PLAY_MUSIC", "PAUSE", "NEXT", "PREVIOUS", "NAVIGATE_HOME",
        "VOLUME_UP", "VOLUME_DOWN", "OPEN_APP", "NAVIGATE", "SEARCH_PLACE", "SET_VOLUME"
    )
    fun supportsLabel(label: String) = label in supported

    fun supports(text: String, decision: Decision): Boolean {
        val label = decision.label ?: return false
        if (decision.reason != "candidate" || label !in supported || text.length > 256) return false
        val command = text.trim().removeSuffix(".")
        if (command.any { !it.isLetterOrDigit() && !it.isWhitespace() && it != '%' }) return false
        return Slots.infer(label, tokenize(command)) == decision
    }
}
