package com.signapse.drive.lab

import android.content.Context
import android.system.Os
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.security.MessageDigest

/** Only called on a worker thread. Serialize recreation and retries within this process. */
internal object TrialModels {
    @Synchronized fun install(context: Context) {
        val pins = listOf("models.sha256", "r4.sha256").flatMap { name ->
            context.assets.open(name).bufferedReader().use { it.readLines() }
        }.associate { it.substringAfter("  ") to it.substringBefore("  ") }
        val expected = listOf(
            "r4-decoder.onnx", "r4-joiner.onnx", "tokens.txt", "silero.onnx",
            "ft.f32", "ft.json", "svm.f32", "svm.json"
        ).associateWith { pins.getValue(it) } + mapOf(
            "r4-extended.onnx" to context.getString(R.string.cabin_pin),
            "music-veto.f32" to context.getString(R.string.music_verifier_pin),
            "music-veto-bed.f32" to context.getString(R.string.music_bed_pin),
            "wake-prefix.f32" to context.getString(R.string.wake_prefix_pin)
        )
        check(context.assets.list("r")?.toSet() == expected.keys)
        val dir = context.filesDir
        for ((name, pin) in expected) {
            val dest = File(dir, name)
            val pending = File(dir, ".$name.pending")
            // Reuse a fixed temporary name so a process kill cannot accumulate large files.
            if (pending.exists() && !pending.delete()) throw IOException()
            if (dest.isFile && dest.inputStream().use { sha256(it) } == pin) continue
            try {
                val actual = context.assets.open("r/$name").use { input ->
                    pending.outputStream().use { output ->
                        sha256(input, output).also { output.fd.sync() }
                    }
                }
                check(actual == pin) { "Invalid trial asset: $name" }
                Os.rename(pending.path, dest.path)
            } finally {
                pending.delete()
            }
        }
    }

    private fun sha256(input: InputStream, copy: OutputStream? = null): String {
        val digest = MessageDigest.getInstance("SHA-256")
        val buffer = ByteArray(65536)
        while (true) {
            val n = input.read(buffer)
            if (n < 0) break
            digest.update(buffer, 0, n)
            copy?.write(buffer, 0, n)
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }
}
