package com.signapse.drive.lab

import android.Manifest
import android.app.*
import android.content.*
import android.content.pm.PackageManager
import android.media.AudioManager
import android.os.*
import com.signapse.drive.lab.DriveVoice.Stage
import java.io.File

// Process-local opt-in. Never persist a request to record across boot or process death.
internal object DriveTurns {
    private val gate = TriggerGate()
    private val main = Handler(Looper.getMainLooper())
    private lateinit var app: Context
    private lateinit var prefs: DrivePrefs
    private lateinit var voice: DriveVoice
    var screen: ((Stage?, String) -> Unit)? = null
    @Volatile var service: WakeService? = null
        private set
    val background get() = service != null
    val canSpeak get() = allowSpeech(background, stage == Stage.RESULT, gate.owner != null)
    val sample get() = gate.owner == Trigger.SAMPLE
    private var stage: Stage? = null
    private var message = "Thử nói “Mở bản đồ” hoặc “Bài tiếp theo”."
    var wakeCheck = "NONE"
        private set
    private var fixture: FloatArray? = null
    private var mockFile: File? = null
    private var observer: ((Verdict, Delivery) -> Unit)? = null
    private val restart = Runnable { arm() }
    private val deadline = Runnable { stop("Đã hết thời gian chờ lệnh") }

    fun init(context: Context) {
        if (::voice.isInitialized) return
        app = context.applicationContext
        prefs = DrivePrefs(app)
        voice = DriveVoice(app) { state, text ->
            val done = state == Stage.ERROR || state == Stage.RESULT
            show(state, text)
            if (done) {
                gate.end()
                if (state == Stage.ERROR && background) stop(text)
                else if (background && fixture == null) main.postDelayed(restart, 700)
            }
        }
    }

    // Only emulator instrumentation sets these in memory. No intent extras or file paths from callers.
    fun simulate(input: FloatArray?, file: File?, report: (Verdict, Delivery) -> Unit) {
        fixture = input
        mockFile = file
        observer = report
    }

    fun notice(text: String) {
        if (!background && gate.owner == null) show(null, text)
    }
    fun sync() { screen?.invoke(stage, message) }
    private fun show(state: Stage?, text: String) {
        stage = state
        message = text
        sync()
        service?.indicate(if (state == Stage.RESULT) "Đã xử lý xong" else text)
        FloatingMic.state(FloatingMic.State.valueOf(if (state == null || state == Stage.RESULT) "IDLE" else state.name))
    }

    fun safe(source: Trigger? = null): Boolean = app.getSystemService(PowerManager::class.java)?.isInteractive == true &&
        app.getSystemService(KeyguardManager::class.java)?.isDeviceLocked == false &&
        app.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED &&
        app.getSystemService(AudioManager::class.java)?.let { audio ->
            audio.mode == AudioManager.MODE_NORMAL &&
                liveInputAllowed(source, prefs.enabled, prefs.wheel, audio.isMicrophoneMute)
        } == true &&
        (!background || service?.visible() == true)

    fun enable(owner: WakeService) {
        service = owner
        // Satisfy startForegroundService even if permission changed in transit.
        // No recorder is scheduled until all checks pass.
        show(null, "Đang chuẩn bị nghe nền…")
        if (!safe() || gate.owner != null) { stop("Chưa thể nghe nền"); return }
        main.postDelayed(restart, 700)
    }

    private fun arm() {
        if (!background || gate.owner != null || fixture?.isEmpty() == true) return
        if (!safe()) { stop("Kiểm tra quyền, màn hình và âm thanh"); return }
        show(null, "Đang chuẩn bị bộ dò từ gọi…")
        voice.listen(fixture, { show(null, "Đang chờ “Trợ lý ơi”") }, {
            if (gate.request(Trigger.WAKE, SystemClock.elapsedRealtime()) == Effect.START) {
                show(Stage.PREPARING, "Đang thu câu có từ gọi…")
                main.postDelayed(deadline, 12_000)
            } else cancel()
        }) { packet ->
            main.removeCallbacks(deadline)
            if (packet == null) lostInput()
            else request(Trigger.WAKE, packet)
        }
    }

    fun lostInput() = stop("Đã dừng. Kiểm tra mic, quyền và mô hình từ gọi.")

    fun request(source: Trigger, packet: WakePacket? = null, repeat: Int = 0) {
        if (repeat != 0) return
        if (source != Trigger.SAMPLE && !safe(source)) {
            packet?.audio?.fill(0f)
            stop("Cần mở khóa, quyền micro và đường âm thanh sẵn sàng")
            return
        }
        // The onset already claimed the turn. Only its current worker may complete it.
        val effect = if (source == Trigger.WAKE) {
            if (packet != null && gate.owner == Trigger.WAKE) Effect.START else Effect.IGNORE
        } else gate.request(source, SystemClock.elapsedRealtime())
        when (effect) {
            Effect.IGNORE -> { packet?.audio?.fill(0f); return }
            Effect.CANCEL -> { cancel(); return }
            Effect.START -> Unit
        }
        main.removeCallbacks(restart)
        main.removeCallbacks(deadline)
        val wav = if (sample) File(app.filesDir, "0.wav") else if (packet == null) mockFile else null
        voice.start(wav, observer != null && !sample, { verdict, delivery ->
            wakeCheck = packet?.check ?: "NONE"
            observer?.invoke(verdict, delivery)
        }, packet) {
            source == Trigger.SAMPLE || safe(source)
        }
    }

    fun hidden() {
        if (gate.owner == Trigger.TOUCH || sample || (!background && gate.owner != null)) cancel()
    }
    fun trim() = voice.trim()
    fun cancel() {
        main.removeCallbacks(restart)
        main.removeCallbacks(deadline)
        voice.cancel()
        gate.end()
        show(null, if (background) "Đã hủy lệnh" else "Đã hủy. Micro đã tắt.")
        if (background) main.postDelayed(restart, 700)
    }
    fun stop(reason: String = "Đã tắt nghe nền. Chạm để bật lại.") {
        val old = service
        service = null
        cancel()
        old?.stopForeground(Service.STOP_FOREGROUND_REMOVE)
        old?.stopSelf()
        show(null, reason)
    }
}

class WakeService : Service() {
    private val manager by lazy { getSystemService(NotificationManager::class.java)!! }
    private val audio by lazy { getSystemService(AudioManager::class.java)!! }
    private val mode = AudioManager.OnModeChangedListener(::onMode)
    internal fun onMode(value: Int) {
        if (value != AudioManager.MODE_NORMAL) interrupt()
    }
    internal fun onScreen(action: String?) {
        if (action == Intent.ACTION_SCREEN_OFF) interrupt()
    }
    private val channelChanged = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (!visible()) interrupt()
        }
    }
    private val sleep = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = onScreen(intent.action)
    }
    private fun interrupt() {
        if (DriveTurns.service === this) DriveTurns.stop("Đã ngắt nghe nền. Bật lại khi sẵn sàng.")
    }
    override fun onCreate() {
        super.onCreate()
        DriveTurns.init(this)
        manager.createNotificationChannel(NotificationChannel("wake", "Nghe nền", NotificationManager.IMPORTANCE_LOW))
        registerReceiver(sleep, IntentFilter(Intent.ACTION_SCREEN_OFF), RECEIVER_NOT_EXPORTED)
        registerReceiver(channelChanged, IntentFilter().apply {
            addAction(NotificationManager.ACTION_APP_BLOCK_STATE_CHANGED)
            addAction(NotificationManager.ACTION_NOTIFICATION_CHANNEL_BLOCK_STATE_CHANGED)
        }, RECEIVER_NOT_EXPORTED)
        audio.addOnModeChangedListener(mainExecutor, mode)
    }
    fun visible() = manager.areNotificationsEnabled() &&
        (manager.getNotificationChannel("wake")?.importance ?: 0) > 0

    fun indicate(text: String) {
        val stop = PendingIntent.getService(this, 0, Intent(this, WakeService::class.java).setAction("STOP"),
            PendingIntent.FLAG_IMMUTABLE)
        val open = PendingIntent.getActivity(this, 1, Intent(this, DriveActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        startForeground(4, Notification.Builder(this, "wake")
            .setSmallIcon(R.drawable.ic_float_mic).setContentTitle("Drive · Nghe nền thử nghiệm")
            .setContentText(text).setContentIntent(open).setOngoing(true).setOnlyAlertOnce(true)
            .setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)
            .addAction(Notification.Action.Builder(null, "Dừng ngay", stop).build()).build())
    }
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action != "START") {
            interrupt()
            stopSelf()
        } else if (!DriveTurns.background) {
            // Even if the user disabled Drive while START was queued, promote
            // first. enable() checks the latest switches before arming the mic.
            runCatching { DriveTurns.enable(this) }.onFailure { DriveTurns.stop("Không thể bật dịch vụ nghe nền") }
        } else if (!DriveTurns.safe()) {
            interrupt()
        }
        return START_NOT_STICKY
    }
    override fun onDestroy() {
        unregisterReceiver(sleep)
        unregisterReceiver(channelChanged)
        audio.removeOnModeChangedListener(mode)
        interrupt()
        super.onDestroy()
    }
    override fun onBind(intent: Intent?) = null
}

class AssistEntry : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val prefs = DrivePrefs(this)
        if (prefs.enabled && prefs.wheel && savedInstanceState == null && intent.action in setOf(Intent.ACTION_ASSIST, "android.intent.action.VOICE_ASSIST")) {
            DriveTurns.init(this)
            if (DriveTurns.background) DriveTurns.request(Trigger.KEY)
            else startActivity(DriveActivity.talkIntent(this).putExtra("key", true))
        }
        finish()
    }
}
