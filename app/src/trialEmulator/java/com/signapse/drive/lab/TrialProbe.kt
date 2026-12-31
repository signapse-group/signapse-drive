package com.signapse.drive.lab

import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** Emulator only. Replay the packaged recognizer in simulation, never dispatch. */
class TrialProbe : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    override fun onStart() {
        val out = Bundle()
        val app = targetContext
        val folder = File(app.filesDir, "trial-fixtures")
        lateinit var engine: DriveVoice
        var error = false
        var pending = CountDownLatch(1)
        runOnMainSync {
            engine = DriveVoice(app) { stage, _ ->
                if (stage == DriveVoice.Stage.ERROR) {
                    error = true
                    pending.countDown()
                }
            }
        }
        val code = try {
            val tiny = app.resources.getBoolean(R.bool.use_tiny_asr)
            check(app.packageName == if (tiny) "com.signapse.drive.tinytest" else "com.signapse.drive.r4control")
            out.putString("engine", if (tiny) "TinyASR" else "R4")
            check(app.assets.list("r")!!.all { File(app.filesDir,it).isFile })
            check(File(app.filesDir,"wake-prefix.f32").length() == 53300L)
            val results = mutableListOf<String>()
            for (id in 0..6) {
                pending = CountDownLatch(1)
                var result: Verdict? = null
                var sent = false
                runOnMainSync {
                    engine.start(File(folder,"$id.wav"), false, { verdict, delivery ->
                        sent = delivery.sent
                        result = verdict
                        pending.countDown()
                    })
                }
                check(pending.await(40,TimeUnit.SECONDS) && !error && !sent)
                val v = checkNotNull(result)
                val matches = when (id) {
                    0 -> v.label == "OPEN_APP" && v.parameter in setOf("bản đồ","google maps")
                    1 -> v.label == "PAUSE" && v.parameter == null
                    2 -> v.label == "NEXT" && v.parameter == null
                    3 -> v.label == "PLAY_MUSIC" && v.parameter == null
                    4 -> v.label == "NAVIGATE" && v.parameter == "hà nội"
                    else -> v.outcome == Outcome.REJECT
                }
                // Complete both simulated suites for diagnosis, but fail on any wrong acceptance.
                if (v.outcome == Outcome.ACCEPT && (id >= 5 || !matches)) {
                    results.add("WRONG_${v.label}")
                    continue
                }
                results.add(if (matches && (id >= 5 || v.outcome == Outcome.ACCEPT)) "ok" else v.outcome.name)
            }
            val template = spectrum(pcm(File(folder,"7.wav").readBytes()))
            check(template.isNotEmpty())
            val distances = listOf(8,9,10,0,1,2,3,4,5,6).map { id ->
                val query = spectrum(pcm(File(folder,"$id.wav").readBytes()))
                val score = prefixDistance(template, query)
                if (query.size < template.size/2) check(score == Double.POSITIVE_INFINITY)
                else check(score.isFinite() && score >= 0)
                score
            }
            out.putString("decisions", results.joinToString(","))
            out.putString("distances", distances.joinToString(","))
            if (results.any { it.startsWith("WRONG_") }) Activity.RESULT_CANCELED else Activity.RESULT_OK
        } catch (e: Exception) {
            out.putString("failure", e.javaClass.simpleName + " " + e.stackTrace.firstOrNull()?.lineNumber)
            Activity.RESULT_CANCELED
        } finally {
            runOnMainSync { engine.close() }
        }
        finish(code,out)
    }
}
