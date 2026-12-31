package com.signapse.drive.lab

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.concurrent.thread

class TrialActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var retry: Button
    private var resumed = false
    private var ready = false

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        status = TextView(this).apply {
            gravity = Gravity.CENTER
            textSize = 23f
            setTextColor(0xffeafdf8.toInt())
        }
        retry = Button(this).apply {
            text = "Thử lại"
            setOnClickListener { prepare() }
        }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setBackgroundColor(0xff051622.toInt())
            addView(TextView(context).apply {
                text = "Signapse Drive"
                textSize = 32f
                setTextColor(0xff12d6b1.toInt())
            })
            addView(status)
            addView(retry)
        })
        prepare()
    }

    private fun prepare() {
        retry.visibility = View.GONE
        status.text = "Đang kiểm tra bộ nhận giọng nói ngoại tuyến…"
        val app = applicationContext
        thread(name = "DriveTrialInstall") {
            val error = try {
                TrialModels.install(app)
                null
            } catch (_: IllegalStateException) {
                "Bộ nhận giọng nói không khớp bản R. Hãy cài lại APK thử nghiệm BS12."
            } catch (_: Exception) {
                "Không thể chuẩn bị dữ liệu. Kiểm tra dung lượng trống rồi thử lại."
            }
            runOnUiThread {
                if (isDestroyed || isFinishing) return@runOnUiThread
                if (error == null) {
                    ready = true
                    openWhenReady()
                } else {
                    status.text = error
                    retry.visibility = View.VISIBLE
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        openWhenReady()
    }

    override fun onPause() {
        resumed = false
        super.onPause()
    }

    private fun openWhenReady() {
        if (!resumed || !ready || isFinishing) return
        ready = false
        startActivity(Intent(this, DriveActivity::class.java))
        finish()
    }
}
