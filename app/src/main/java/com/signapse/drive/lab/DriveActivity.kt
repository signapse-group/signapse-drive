package com.signapse.drive.lab

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.speech.tts.TextToSpeech
import android.view.*
import android.widget.*
import com.signapse.drive.lab.DriveVoice.Stage
import java.io.File
import java.util.UUID

class DriveActivity : Activity() {
    companion object {
        private const val TALK = "com.signapse.drive.lab.TALK"
        private val token = UUID.randomUUID().toString()
        fun talkIntent(context: Context) = Intent(context, DriveActivity::class.java)
            .setAction(TALK).putExtra("origin", token).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    private var key = false
    private val prefs by lazy { DrivePrefs(this) }
    private lateinit var panel: DrivePanel
    private var status = ""
    private var detail = ""
    private val listener: (Stage?, String) -> Unit = { state, text ->
        replay = DriveTurns.sample
        render(state, text)
    }
    private var tts: TextToSpeech? = null
    private var localVoice = false
    private var active = false
    private var pendingTalk = false
    private var pendingOverlay = false
    private var replay = false

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        DriveTurns.init(this)
        setRecentsScreenshotEnabled(false)
        window.setDecorFitsSystemWindows(false)
        val sample = applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE != 0 && File(filesDir, "0.wav").isFile
        panel = DrivePanel(this, prefs, sample, ::control)
        panel.tab = state?.getInt("tab") ?: 0
        setContentView(panel)
        window.insetsController?.apply {
            systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsets.Type.systemBars())
        }
        control(Control.STYLE)
        render(null, "Thử nói “Mở bản đồ” hoặc “Bài tiếp theo”.")
        pendingTalk = state == null && fromOverlay(intent)
        key = pendingTalk && intent.getBooleanExtra("key", false)
        pendingOverlay = state?.getBoolean("overlay") == true
        tts = TextToSpeech(this) { code ->
            if (code == TextToSpeech.SUCCESS) {
                val engine = tts ?: return@TextToSpeech
                val vi = engine.voices?.firstOrNull { it.locale.language == "vi" && !it.isNetworkConnectionRequired }
                localVoice = vi != null && engine.setVoice(vi) == TextToSpeech.SUCCESS
            }
        }
    }

    private fun fromOverlay(request: Intent) = request.action == TALK && request.getStringExtra("origin") == token

    override fun onNewIntent(request: Intent) {
        super.onNewIntent(request)
        pendingTalk = fromOverlay(request)
        key = pendingTalk && request.getBooleanExtra("key", false)
    }

    override fun onSaveInstanceState(out: Bundle) {
        out.putInt("tab", panel.tab)
        out.putBoolean("overlay", pendingOverlay)
        super.onSaveInstanceState(out)
    }

    override fun onResume() {
        super.onResume()
        DriveTurns.screen = listener
        if (DriveTurns.background && !DriveTurns.safe()) DriveTurns.stop()
        else DriveTurns.sync()
        if (!Settings.canDrawOverlays(this)) FloatingMic.hide()
        if (pendingOverlay) {
            pendingOverlay = false
            if (Settings.canDrawOverlays(this)) showOverlay()
        }
        refreshPanel()
        val start = pendingTalk && prefs.enabled && (!key || prefs.wheel)
        pendingTalk = false
        if (start) {
            panel.tab = 0
            tts?.stop()
            if (key) DriveTurns.request(Trigger.KEY) else toggleTalk()
        }
    }

    private fun refreshPanel() {
        panel.update(checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED,
            Settings.canDrawOverlays(this), active, status, detail)
    }

    private fun openSettings(action: String) {
        runCatching { startActivity(Intent(action, Uri.parse("package:$packageName"))) }
            .onFailure { Toast.makeText(this, "Không mở được cài đặt", Toast.LENGTH_LONG).show() }
    }

    private fun control(command: Control) {
        when (command) {
            Control.ENABLE -> {
                prefs.enabled = !prefs.enabled
                if (!prefs.enabled) {
                    pendingTalk = false
                    pendingOverlay = false
                    tts?.stop()
                    FloatingMic.hide()
                    DriveTurns.stop("Trợ lý đã tắt")
                } else DriveTurns.notice("Chạm Thử lệnh để bắt đầu.")
            }
            Control.WHEEL -> prefs.wheel = !prefs.wheel
            Control.WAKE -> toggleWake()
            Control.OVERLAY -> toggleOverlay()
            Control.RECORD -> if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED)
                openSettings(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
            else requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
            Control.PERMISSION -> openSettings(Settings.ACTION_MANAGE_OVERLAY_PERMISSION)
            Control.MEDIA -> android.app.AlertDialog.Builder(this@DriveActivity)
                .setTitle("Điều khiển phiên nhạc")
                .setMessage("Quyền truy cập thông báo là tùy chọn. Android cho phép xem thông báo. Drive chỉ dùng phiên nhạc, không đọc hoặc lưu nội dung thông báo.")
                .setNegativeButton("Để sau", null)
                .setPositiveButton("Mở cài đặt") { _, _ ->
                    runCatching { startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) }
                        .onFailure { render(null, "Không mở được cài đặt quyền") }
                }.show()
            Control.TALK -> toggleTalk()
            Control.SAMPLE -> begin(true)
            Control.PREVIEW -> if (!active && prefs.enabled) {
                if (FloatingMic.visible || DriveTurns.background) moveTaskToBack(true)
                else {
                    panel.tab = 1
                    Toast.makeText(this, "Bật micro nổi để thử từ màn hình chính", Toast.LENGTH_SHORT).show()
                }
            }
            Control.STYLE, Control.RESET -> {
                FloatingMic.customize(this, prefs.size, prefs.transparency, !prefs.day, command == Control.RESET)
                return
            }
        }
        refreshPanel()
    }

    private fun showOverlay() {
        if (!FloatingMic.show(this)) Toast.makeText(this, R.string.floating_failed, Toast.LENGTH_LONG).show()
    }

    private fun toggleOverlay() {
        when {
            FloatingMic.visible -> FloatingMic.hide()
            Settings.canDrawOverlays(this) -> showOverlay()
            else -> {
                pendingOverlay = true
                runCatching {
                    startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
                }.onFailure {
                    pendingOverlay = false
                    Toast.makeText(this, R.string.floating_failed, Toast.LENGTH_LONG).show()
                }
            }
        }
    }

    override fun onKeyDown(code: Int, event: KeyEvent): Boolean {
        if (!assistantKey(code) || !prefs.enabled || !prefs.wheel)
            return super.onKeyDown(code, event)
        if (event.repeatCount == 0) tts?.stop()
        DriveTurns.request(Trigger.KEY, repeat = event.repeatCount)
        return true
    }

    private fun toggleWake() {
        if (DriveTurns.background) { DriveTurns.stop(); return }
        if (active) return
        val missing = listOf(Manifest.permission.RECORD_AUDIO, Manifest.permission.POST_NOTIFICATIONS)
            .filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isNotEmpty()) { requestPermissions(missing.toTypedArray(), 4); return }
        tts?.stop()
        runCatching { startForegroundService(Intent(this, WakeService::class.java).setAction("START")) }
            .onFailure { render(null, "Không thể khởi động nghe nền") }
    }

    private fun toggleTalk() {
        when {
            active -> DriveTurns.request(Trigger.TOUCH)
            checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED -> begin(false)
            else -> requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
        }
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, permissions, results)
        if (code == 4) {
            val ok = results.isNotEmpty() && results.all { it == PackageManager.PERMISSION_GRANTED }
            DriveTurns.notice(if (ok) "Đã cấp quyền. Chạm Câu đánh thức để bật."
                else "Cần quyền micro và thông báo. Kiểm tra trong Cài đặt.")
        }
        if (code == 1) panel.tab = 0
        if (code == 1) DriveTurns.notice(if (results.firstOrNull() == PackageManager.PERMISSION_GRANTED)
            "Đã cấp quyền. Chạm Thử lệnh để bắt đầu." else "Cần quyền micro để nghe. Bạn có thể cấp trong Cài đặt.")
    }

    private fun begin(sample: Boolean) {
        tts?.stop()
        DriveTurns.request(if (sample) Trigger.SAMPLE else Trigger.TOUCH)
    }

    private fun render(stage: Stage?, message: String) {
        active = stage == Stage.PREPARING || stage == Stage.LISTENING || stage == Stage.PROCESSING
        status = when (stage) {
            Stage.PREPARING -> "Đang chuẩn bị…"
            Stage.LISTENING -> if (replay) "Đang đọc WAV" else "Đang nghe…"
            Stage.PROCESSING -> "Đang xử lý…"
            Stage.RESULT -> if (replay) "Kết quả WAV" else "Kết quả"
            Stage.ERROR -> "Thử lại"
            null -> ""
        }
        if (active || (stage != null && detail != message)) panel.tab = 0
        detail = message
        refreshPanel()
        FloatingMic.state(FloatingMic.State.valueOf(if (stage == null || stage == Stage.RESULT) "IDLE" else stage.name))
        if (stage == Stage.RESULT && localVoice && DriveTurns.canSpeak && hasWindowFocus()) tts?.speak(message, TextToSpeech.QUEUE_FLUSH, null, "result")
    }

    override fun onStop() {
        if (DriveTurns.screen === listener) {
            DriveTurns.screen = null
            DriveTurns.hidden()
        }
        tts?.stop()
        super.onStop()
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (level == TRIM_MEMORY_RUNNING_LOW || level == TRIM_MEMORY_RUNNING_CRITICAL || level >= TRIM_MEMORY_BACKGROUND) DriveTurns.trim()
    }

    override fun onDestroy() {
        tts?.shutdown()
        super.onDestroy()
    }
}
