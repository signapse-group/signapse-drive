package com.signapse.drive.lab

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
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
    @Volatile private var visible = false
    private var keys = 0

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(40, 32, 40, 32)
        }
        panel.addView(TextView(this).apply {
            text = "Signapse Drive  /  M1     •     BS12     /     ARM64"
            textSize = 26f
        })
        probe = Button(this).apply {
            text = "Đo tín hiệu micro trong 2 giây · không lưu âm"
            setOnClickListener {
                if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    measure { mic() }
                } else {
                    requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
                }
            }
        }
        panel.addView(probe)
        status = TextView(this).apply {
            textSize = 18f
            text = "Sẵn sàng thử phím trợ lý. Chỉ đo trong ứng dụng."
        }
        panel.addView(status)
        setContentView(ScrollView(this).apply { addView(panel) })
        // Only a one-shot request in app-private storage can schedule a batch.
        val request = File(filesDir, "batch")
        if (request.isFile) {
            val args = request.readText().trim().split(" ")
            if (request.delete()) measure {
                Benchmark(this).run(args[0], args[1].toInt(), args.getOrNull(2)?.let(Profile::valueOf))
            }
        }
    }

    private fun measure(task: () -> String) {
        probe.isEnabled = false
        status.text = "Đang đo…"
        worker.execute {
            val result = try { task() } catch (e: Exception) {
                "ERROR ${e.javaClass.simpleName}"
            } catch (e: LinkageError) {
                "ERROR JNI"
            }
            val temp = File(filesDir, "report.tmp")
            temp.writeText(result)
            check(temp.renameTo(File(filesDir, "report")))
            runOnUiThread {
                if (!isDestroyed) {
                    status.text = result
                    probe.isEnabled = true
                }
            }
        }
    }

    private fun mic(): String {
        check(visible && checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED)
        val format = AudioFormat.Builder().setSampleRate(16000)
            .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT).build()
        val recorder = AudioRecord.Builder().setAudioSource(MediaRecorder.AudioSource.MIC)
            .setAudioFormat(format).setBufferSizeInBytes(16000).build()
        val frame = ShortArray(320)
        return try {
            recorder.startRecording()
            var nonzero = 0
            var total = 0
            while (visible && total < 32000) {
                val n = recorder.read(frame, 0, minOf(frame.size, 32000-total))
                check(n > 0)
                for (i in 0 until n) if (frame[i].toInt() != 0) nonzero++
                total += n
            }
            "samples=$total nonzero=$nonzero rate=${recorder.sampleRate} " +
                "route=${recorder.routedDevice?.type} silenced=${recorder.activeRecordingConfiguration?.isClientSilenced}"
        } finally {
            frame.fill(0)
            recorder.release()
        }
    }

    override fun onKeyDown(code: Int, event: KeyEvent): Boolean {
        if (code == KeyEvent.KEYCODE_ASSIST || code == KeyEvent.KEYCODE_VOICE_ASSIST) {
            if (event.repeatCount == 0) status.text = "Phím trợ lý · ${++keys}"
            return true
        }
        return super.onKeyDown(code, event)
    }

    override fun onResume() { super.onResume(); visible = true }
    override fun onPause() { visible = false; super.onPause() }
    override fun onDestroy() { worker.shutdown(); super.onDestroy() }
}
