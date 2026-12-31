package com.signapse.drive.intent

import java.io.File

/** Only the post-policy decision leaves the intent layer. */
class IntentBridge(folder: File) {
    private val hybrid = IntentV3(folder)
    fun evaluate(text: String): Decision = hybrid.evaluate(text).second
}
