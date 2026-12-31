package com.signapse.drive.lab

import android.view.KeyEvent

internal fun assistantKey(code: Int) =
    code == KeyEvent.KEYCODE_ASSIST || code == KeyEvent.KEYCODE_VOICE_ASSIST

internal fun allowSpeech(background: Boolean, result: Boolean, current: Boolean) =
    !background && result && current

internal enum class Trigger { TOUCH, KEY, WAKE, SAMPLE }
internal enum class Effect { START, CANCEL, IGNORE }

// Recheck on delivery as well as at admission. A switch can change during ASR.
internal fun liveInputAllowed(source: Trigger?, enabled: Boolean, wheel: Boolean, muted: Boolean) =
    enabled && !muted && (source != Trigger.KEY || wheel)

internal class TriggerGate {
    var owner: Trigger? = null
        private set
    private var last: Long? = null
    fun end() { owner = null }
    fun request(source: Trigger, now: Long, repeat: Int = 0): Effect {
        if (repeat != 0 || last?.let { now - it < 300 } == true) return Effect.IGNORE
        if (owner != null) {
            if (source != Trigger.TOUCH) return Effect.IGNORE
            last = now
            end()
            return Effect.CANCEL
        }
        last = now
        owner = source
        return Effect.START
    }
}
