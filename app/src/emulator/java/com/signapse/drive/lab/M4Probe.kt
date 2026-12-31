package com.signapse.drive.lab

import android.app.Instrumentation
import android.content.Intent
import android.os.Bundle
import android.os.SystemClock
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class M4Probe : Instrumentation() {
    private lateinit var test: String
    override fun onCreate(arguments: Bundle) {
        test = requireNotNull(arguments.getString("case"))
        start()
    }

    override fun onStart() {
        val app = targetContext
        val screen = startActivitySync(Intent(app, DriveActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        val done = CountDownLatch(1)
        val output = Bundle()
        val command = File(app.filesDir, "0.wav")
        fun wav(name: String) = pcm(File(app.filesDir, name).readBytes())
        val input = when (test) {
            "denied" -> FloatArray(0)
            "joined" -> wav("9.wav")
            "longPause" -> wav("8.wav") + FloatArray(19200) + wav("0.wav")
            "partial" -> wav("8.wav") + FloatArray(11200) + wav("0.wav").copyOf(2000)
            "pause" -> wav("8.wav") + FloatArray(11200) + wav("0.wav")
            "negative" -> wav("10.wav")
            "bare" -> wav("8.wav")
            else -> FloatArray(0)
        } + FloatArray(48000)
        runOnMainSync {
            check(!DriveTurns.background)
            DriveTurns.simulate(if (test in setOf("denied", "key", "cancel", "stop", "sleep", "call", "mic", "tts")) FloatArray(0) else input, command) { verdict, delivery ->
                output.putString("wake", DriveTurns.wakeCheck)
                output.putString("result", "${verdict.outcome}/${verdict.label}/${delivery.sent}")
                done.countDown()
            }
            app.startForegroundService(Intent(app, WakeService::class.java).setAction("START"))
        }
        if (test == "denied") {
            SystemClock.sleep(1000)
            runOnMainSync {
                check(!DriveTurns.background)
                check(!app.getSystemService(android.app.NotificationManager::class.java)!!.areNotificationsEnabled())
            }
            output.putString("result", "DENIED")
            finish(-1, output)
            return
        }
        for (i in 1..40) {
            SystemClock.sleep(25)
            var enabled = false
            runOnMainSync { enabled = DriveTurns.background }
            if (enabled) break
        }
        runOnMainSync {
            check(DriveTurns.background)
            check(screen.moveTaskToBack(true))
        }
        for (i in 1..40) {
            SystemClock.sleep(50)
            var hidden = false
            runOnMainSync { hidden = DriveTurns.screen == null }
            if (hidden) break
        }
        runOnMainSync {
            check(DriveTurns.screen == null)
            output.putString("hidden", "yes")
            when (test) {
                "key", "cancel" -> {
                    val code = android.view.KeyEvent.KEYCODE_ASSIST
                    check(screen.onKeyDown(code, android.view.KeyEvent(android.view.KeyEvent.ACTION_DOWN, code)))
                    check(screen.onKeyDown(code, android.view.KeyEvent(0L, 0L, 0, code, 1)))
                    DriveTurns.request(Trigger.TOUCH)
                    if (test == "cancel") { DriveTurns.cancel(); DriveTurns.stop() }
                }
                "sleep", "call", "mic" -> {
                    DriveTurns.request(Trigger.KEY)
                    when (test) {
                        "call" -> DriveTurns.service!!.onMode(android.media.AudioManager.MODE_IN_CALL)
                        "sleep" -> DriveTurns.service!!.onScreen(Intent.ACTION_SCREEN_OFF)
                        else -> DriveTurns.lostInput()
                    }
                }
                "tts" -> {
                    check(!DriveTurns.canSpeak)
                    DriveTurns.stop()
                }
                "stop" -> {
                    val manager = app.getSystemService(android.app.NotificationManager::class.java)!!
                    val note = manager.activeNotifications.single { it.id == 4 }.notification
                    note.actions.single { it.title.toString() == "Dừng ngay" }.actionIntent.send()
                }
            }
        }
        for (i in 1..300) {
            if (done.await(100, TimeUnit.MILLISECONDS)) break
            var stopped = false
            runOnMainSync { stopped = !DriveTurns.background }
            if (stopped) {
                output.putString("result", "STOP")
                break
            }
        }
        runOnMainSync { DriveTurns.stop() }
        finish(if (output.containsKey("result")) -1 else 0, output)
    }
}
