package com.signapse.drive.lab

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.Bundle
import android.view.KeyEvent
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.io.File
import java.util.concurrent.Executors

class LabActivity : Activity() {
    private val worker = Executors.newSingleThreadExecutor()
    private lateinit var status: TextView
    private lateinit var probe: Button
    private lateinit var trial: Button
    @Volatile private var visible = false
    @Volatile private var epoch = 0L
    private var keys = 0

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(40, 32, 40, 32)
        }
        panel.addView(TextView(this).apply {
            text = getString(R.string.lab_title, Build.VERSION.SDK_INT, Build.SUPPORTED_ABIS.first())
            textSize = 26f
        })
        probe = Button(this).apply {
            setText(R.string.lab_mic)
            setOnClickListener { manual(false) }
        }
        panel.addView(probe)
        trial = Button(this).apply {
            setText(R.string.lab_trial)
            setOnClickListener { manual(true) }
        }
        panel.addView(trial)
        status = TextView(this).apply {
            textSize = 18f
            setText(R.string.lab_ready)
        }
        panel.addView(status)
        setContentView(ScrollView(this).apply { addView(panel) })
        // Only a one-shot request in app-private storage can schedule a batch.
        val request = File(filesDir, "batch")
        if (request.isFile) {
            val args = request.readText().trim().split(" ")
            if (request.delete()) measure {
                if (args == listOf("wake")) return@measure probeWake(filesDir)
                val clips = args.getOrNull(2) == "clips"
                val human = args.getOrNull(2) == "human"
                val index = if (clips || human) 3 else 2
                val profile = args.getOrNull(index)?.let(Profile::valueOf)
                val replay = profile?.stream == true
                val route = if (replay) null else args.getOrNull(index + 1)?.let(Route::valueOf)
                val duration = args.getOrNull(index + if (replay) 1 else 2)?.toInt()
                require(route != Route.MIC)
                val trace = args.last() == "TRACE"
                require(!trace || (replay || (route != null && duration == 0)))
                val probe = if (trace) MemoryProbe() else null
                val bench = Benchmark(this) { probe?.loaded() }
                fun trial() = bench.run(args[0], args[1].toInt(), profile, clips || profile == null,
                    human, route, duration ?: if (replay) 60 else 0)
                val result = probe?.measure(replay, ::trial) ?: trial()
                if (route != null && profile != Profile.PREFIX) {
                    // Only model metadata, never a request to start recording.
                    File(filesDir, "trial-config").writeText("${args[0]} ${args[1]} $profile")
                }
                result
            }
        }
    }

    private fun manual(command: Boolean) {
        val settings = File(filesDir, "trial-config")
        if (command && !settings.isFile) {
            status.setText(R.string.lab_missing)
            return
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
            return // Granting permission never initiates a recording.
        }
        val token = epoch
        measure(token, command) {
            if (!command) return@measure mic(token, null)
            val (model, threads, profile) = settings.readText().split(" ")
            val samples = FloatArray(64000)
            try {
                val info = mic(token, samples)
                check(token == epoch && visible)
                runOnUiThread { if (visible && epoch == token) status.setText(R.string.lab_busy) }
                val result = Benchmark(this).run(model, threads.toInt(), Profile.valueOf(profile),
                    clips = false, human = false, route = Route.MIC, recording = samples)
                check(token == epoch && visible)
                "$info\n$result"
            } finally {
                samples.fill(0f)
            }
        }
    }

    private fun measure(token: Long? = null, command: Boolean = false, task: () -> String) {
        probe.isEnabled = false
        trial.isEnabled = false
        status.setText(if (command) R.string.lab_recording else R.string.lab_busy)
        worker.execute {
            val result = try { task() } catch (e: Exception) {
                "ERROR ${e.javaClass.simpleName}"
            } catch (e: LinkageError) {
                "ERROR JNI"
            }
            if (!command) {
                val temp = File(filesDir, "report.tmp")
                temp.writeText(result)
                check(temp.renameTo(File(filesDir, "report")))
            }
            val display = displayResult(result)
            runOnUiThread {
                if (!isDestroyed) {
                    status.text = if (token != null && token != epoch) getString(R.string.lab_cancelled) else display
                    probe.isEnabled = true
                    trial.isEnabled = true
                }
            }
        }
    }

    private fun displayResult(report: String): String {
        if (!report.contains("caseId=")) return report
        val cases = report.lineSequence().filter { it.startsWith("caseId=") }.toList()
        return getString(R.string.lab_result, cases.count { " correct=true " in it },
            cases.count { " positive=true " in it }, cases.count { " unsafe=true " in it },
            cases.count { " keyword=false wakeVerified=true " in it }) +
            "\n" + report.lineSequence().take(3).joinToString("\n")
    }

    private fun mic(token: Long, samples: FloatArray?): String {
        check(visible && token == epoch && checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED)
        val format = AudioFormat.Builder().setSampleRate(16000)
            .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT).build()
        val recorder = AudioRecord.Builder().setAudioSource(MediaRecorder.AudioSource.MIC)
            .setAudioFormat(format).setBufferSizeInBytes(16000).build()
        val frame = ShortArray(320)
        val limit = samples?.size ?: 32000
        return try {
            check(visible && token == epoch)
            recorder.startRecording()
            var nonzero = 0
            var total = 0
            while (visible && token == epoch && total < limit) {
                val n = recorder.read(frame, 0, minOf(frame.size, limit-total))
                check(n > 0)
                for (i in 0 until n) {
                    if (frame[i].toInt() != 0) nonzero++
                    if (samples != null) samples[total+i] = frame[i] / 32768f
                }
                total += n
            }
            val silenced = recorder.activeRecordingConfiguration?.isClientSilenced
            if (samples != null) check(total == limit && nonzero > 0 && silenced != true)
            "samples=$total nonzero=$nonzero rate=${recorder.sampleRate} " +
                "route=${recorder.routedDevice?.type} silenced=$silenced"
        } finally {
            frame.fill(0)
            recorder.release()
        }
    }

    override fun onKeyDown(code: Int, event: KeyEvent): Boolean {
        if (code == KeyEvent.KEYCODE_ASSIST || code == KeyEvent.KEYCODE_VOICE_ASSIST) {
            if (event.repeatCount == 0) status.text = getString(R.string.lab_key, ++keys)
            return true
        }
        return super.onKeyDown(code, event)
    }

    override fun onResume() { super.onResume(); visible = true }
    override fun onPause() { visible = false; epoch++; super.onPause() }
    override fun onDestroy() { worker.shutdownNow(); super.onDestroy() }
}
