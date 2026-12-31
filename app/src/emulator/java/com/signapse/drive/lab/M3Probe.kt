package com.signapse.drive.lab

import android.app.Instrumentation
import android.content.Intent
import android.os.Bundle
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

// Shell-only instrumentation in the emulator variant. All destinations are test apps.
class M3Probe : Instrumentation() {
    private lateinit var scenario: String
    override fun onCreate(arguments: Bundle) {
        scenario = requireNotNull(arguments.getString("case"))
        start()
    }

    override fun onStart() {
        val app = targetContext
        startActivitySync(Intent(app, DriveActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        val done = CountDownLatch(1)
        val output = Bundle()
        var voice: DriveVoice? = null
        var cancelled = false
        fun report(verdict: Verdict, delivery: Delivery) {
            output.putString("result", "${verdict.outcome}/${verdict.label}/${delivery.sent}/${delivery.observed}")
            done.countDown()
        }
        runOnMainSync {
            if (scenario.startsWith("wav") || scenario == "simulate") {
                val number = if (scenario in setOf("simulate", "wavCancel")) 0 else scenario.removePrefix("wav").toInt()
                require(number in 0..6)
                voice = DriveVoice(app) { stage, _ ->
                    if (stage == DriveVoice.Stage.ERROR) done.countDown()
                    if (!cancelled && scenario == "wavCancel" && stage == DriveVoice.Stage.PROCESSING) {
                        cancelled = true
                        voice!!.cancel()
                        // The same worker must drain the first decode before completing this dry run.
                        voice!!.start(File(app.filesDir, "0.wav"), false, ::report)
                    }
                }
                voice!!.start(File(app.filesDir, "$number.wav"), scenario != "simulate", ::report)
            } else {
                val verdict = when (scenario) {
                    "navigate" -> Verdict(Outcome.ACCEPT, "NAVIGATE", "hà nội")
                    "place" -> Verdict(Outcome.ACCEPT, "SEARCH_PLACE", "trạm xăng")
                    "search" -> Verdict(Outcome.ACCEPT, "SEARCH_MUSIC", "Lab test")
                    "song" -> Verdict(Outcome.ACCEPT, "PLAY_MUSIC", "Lab test")
                    "missing" -> Verdict(Outcome.ACCEPT, "NAVIGATE")
                    "confirm" -> Verdict(Outcome.CONFIRM, "NEXT")
                    "play" -> Verdict(Outcome.ACCEPT, "PLAY_MUSIC")
                    "pause" -> Verdict(Outcome.ACCEPT, "PAUSE")
                    "previous" -> Verdict(Outcome.ACCEPT, "PREVIOUS")
                    "next", "cancel", "duplicate" -> Verdict(Outcome.ACCEPT, "NEXT")
                    else -> error("Unknown case")
                }
                val active = { scenario != "cancel" }
                val gate = FinalGate(active)
                if (gate.claim(verdict)) {
                    dispatch(app, verdict, true, active) { report(verdict, it) }
                    if (scenario == "duplicate") check(!gate.claim(verdict))
                } else report(verdict, Delivery(false, ""))
            }
        }
        done.await(35, TimeUnit.SECONDS)
        runOnMainSync { voice?.close() }
        finish(if (output.containsKey("result")) -1 else 0, output)
    }
}
