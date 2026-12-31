package com.signapse.drive.lab

import android.app.Activity
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.*
import kotlin.math.roundToInt

internal class DrivePrefs(context: Context) {
    private val data = context.getSharedPreferences("drive-panel", Context.MODE_PRIVATE)
    // Prototype selections are local previews. Dispatch only supports the M3 targets.
    fun selection(key: String) = data.getInt("preview-$key", 0)
    fun select(key: String, index: Int) = data.edit().putInt("preview-$key", index).apply()

    var enabled: Boolean
        get() = data.getBoolean("enabled", true)
        set(value) = data.edit().putBoolean("enabled", value).apply()
    var wheel: Boolean
        get() = data.getBoolean("wheel", true)
        set(value) = data.edit().putBoolean("wheel", value).apply()
    var day: Boolean
        get() = data.getBoolean("day", false)
        set(value) = data.edit().putBoolean("day", value).apply()
    var size: Int
        get() = data.getInt("size", 80)
        set(value) = data.edit().putInt("size", value).apply()
    var transparency: Int
        get() = data.getInt("transparency", 10)
        set(value) = data.edit().putInt("transparency", value).apply()
}

internal enum class Control { ENABLE, WAKE, WHEEL, OVERLAY, RECORD, PERMISSION, MEDIA, TALK, SAMPLE, PREVIEW, RESET, STYLE }

/** Native counterpart of prototype/drive.js. Only the Activity can initiate a voice turn. */
internal class DrivePanel(
    private val host: Activity,
    private val prefs: DrivePrefs,
    private val sample: Boolean,
    private val action: (Control) -> Unit
) : FrameLayout(host) {
    private val tabs = listOf("Trợ lý", "Micro nổi", "Ứng dụng mặc định", "Quyền và hệ thống")
    private val icons = listOf(R.drawable.ui_audio_lines, R.drawable.ui_mic, R.drawable.ui_list_music, R.drawable.ui_shield_check)
    var tab = 0
    private var scale = 1f
    private fun px(n: Int) = (scale * n).roundToInt()
    private fun color(night: String, day: String) = Color.parseColor(if (prefs.day) day else night)
    private val bg get() = color("#051622", "#eff7f7")
    private val surface get() = color("#0e2838", "#ffffff")
    private val lift get() = color("#183848", "#e0efef")
    private val line get() = color("#254251", "#c9dfdf")
    private val fg get() = color("#eafdf8", "#061d2c")
    private val muted get() = color("#abc1cd", "#465f6e")
    private val green get() = color("#38e5c3", "#006b59")
    private val accent get() = color("#12d6b1", "#00d1a0")
    private val ink = Color.parseColor("#061d2c")
    private var record = false
    private var permission = false
    private var active = false
    private var status = ""
    private var detail = ""

    fun update(microphone: Boolean, overlay: Boolean, busy: Boolean, title: String, message: String) {
        record = microphone
        permission = overlay
        active = busy
        status = title
        detail = message
        drawPanel()
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        post { drawPanel() }
    }

    private fun shape(fill: Int, radius: Int, outline: Boolean = false) = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = scale * radius
        if (outline) setStroke(1, line)
    }

    private fun row(vertical: Boolean = false) = LinearLayout(context).apply {
        orientation = if (vertical) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL or Gravity.START
    }

    private fun LinearLayout.put(child: View, w: Int = -2, h: Int = -2, weight: Float = 0f) {
        addView(child, LinearLayout.LayoutParams(if (w < 0) w else px(w), if (h < 0) h else px(h), weight))
    }
    private fun LinearLayout.gap(n: Int) = put(Space(context), n, n)
    private fun LinearLayout.push() = put(Space(context), 0, 0, 1f)

    private fun label(value: String, size: Int = 22, tint: Int = fg, bold: Boolean = true) = TextView(context).apply {
        text = value
        setTextColor(tint)
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, scale * size)
        typeface = Typeface.create(Typeface.SANS_SERIF, if (bold) 600 else 400, false)
        includeFontPadding = false
        gravity = Gravity.CENTER_VERTICAL
    }
    private fun icon(id: Int, tint: Int? = green) = ImageView(context).apply {
        setImageResource(id)
        if (tint != null) setColorFilter(tint)
    }
    private fun View.tap(name: String, run: () -> Unit) {
        contentDescription = name
        isFocusable = true
        foreground = RippleDrawable(ColorStateList.valueOf(0x337faaa9), null, shape(Color.WHITE, 16))
        setOnClickListener { run() }
    }
    private fun button(name: String, image: Int, click: () -> Unit, primary: Boolean = false, round: Boolean = false) = row().apply {
        val tint = if (primary) ink else fg
        background = shape(if (primary) accent else surface, if (round) 30 else 18, !primary)
        gravity = Gravity.CENTER
        if (!round) gap(23)
        if (image != 0 && (primary || round)) put(icon(image, tint), 26, 26)
        if (!round) {
            if (primary && image != 0) gap(12)
            put(label(name, 20, tint))
            if (!primary && image != 0) { gap(12); put(icon(image, tint), 22, 22) }
            gap(23)
        }
        tap(name, click)
    }

    private fun header() = row().apply {
        put(icon(if (prefs.day) R.drawable.ui_logo_light else R.drawable.ui_logo_dark, null), 52, 52)
        gap(12)
        put(label("Signapse ", 29))
        put(label("Drive", 29, green))
        push()
        val ready = prefs.enabled && record
        put(View(context).apply { background = shape(if (ready) accent else 0xffeda652.toInt(), 5) }, 10, 10)
        gap(10)
        val text = when {
            !prefs.enabled -> "Trợ lý đã tắt"
            status.isNotEmpty() -> status
            !record -> "Cần quyền micro"
            else -> "Sẵn sàng"
        }
        put(label(text, 20, muted, false).apply { accessibilityLiveRegion = ACCESSIBILITY_LIVE_REGION_POLITE })
        gap(32)
        put(button(if (prefs.day) "Chế độ đêm" else "Chế độ ngày",
            if (prefs.day) R.drawable.ui_moon else R.drawable.ui_sun, {
                prefs.day = !prefs.day
                action(Control.STYLE)
                drawPanel()
            }, round = true), 54, 54)
        gap(16)
        put(button("Thử chạy nền", R.drawable.ui_arrow_up_right, { action(Control.PREVIEW) }), h = 54)
    }

    private fun navigation() = row(true).apply {
        gravity = Gravity.TOP
        tabs.forEachIndexed { i, name ->
            val tint = if (i == tab) green else muted
            put(row().apply {
                isSelected = i == tab
                if (isSelected) background = shape(color("#073136", "#ceefeb"), 18)
                gap(20)
                put(icon(icons[i], tint), 29, 29)
                gap(17)
                put(label(name, 22, tint))
                tap(name) { tab = i; drawPanel() }
            }, -1, 82)
            gap(10)
        }
    }

    private fun LinearLayout.setting(name: String, hint: String, image: Int = 0): LinearLayout {
        if (childCount > 0) put(View(context).apply { setBackgroundColor(line) }, -1, 1)
        return row().also { item ->
            put(item, -1, if (tab == 0 || tab == 2) 130 else 109)
            if (image != 0) { item.put(icon(image), 30, 30); item.gap(20) }
            item.put(row(true).apply {
                put(label(name))
                if (hint.isNotEmpty()) { gap(7); put(label(hint, 18, muted, false)) }
            }, 0, -2, 1f)
        }
    }

    private fun LinearLayout.toggle(name: String, hint: String, image: Int, checked: Boolean, control: Control?) {
        setting(name, hint, image).apply {
            put(row().apply {
                background = shape(if (checked) accent else muted, 24)
                gap(5)
                if (checked) push()
                put(View(context).apply { background = shape(if (checked) ink else bg, 13) }, 26, 26)
                gap(5)
            }, 60, 36)
            if (control == null) { alpha = .6f; isEnabled = false }
            else tap(name) { action(control) }
            accessibilityDelegate = object : AccessibilityDelegate() {
                override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                    super.onInitializeAccessibilityNodeInfo(host, info)
                    info.className = "android.widget.Switch"
                    info.isCheckable = true
                    info.isChecked = checked
                }
            }
        }
    }

    private fun LinearLayout.microphone() {
        toggle("Hiển thị micro nổi", if (permission) "Chạm để nói, kéo để di chuyển" else "Cần quyền hiển thị trên ứng dụng khác",
            R.drawable.ui_mic, FloatingMic.visible, Control.OVERLAY.takeIf { prefs.enabled })
        val preview = icon(R.drawable.ui_mic, ink)
        fun refresh() {
            val d = px(prefs.size)
            preview.layoutParams = LinearLayout.LayoutParams(d, d)
            val pad = (d * .265f).roundToInt()
            preview.setPadding(pad, pad, pad, pad)
            preview.alpha = 1f - prefs.transparency / 100f
            preview.background = shape(accent, 52)
        }
        fun slider(name: String, start: Int, step: Int, count: Int, value: Int, unit: String, save: (Int) -> Unit) {
            val output = label("$value$unit").apply { gravity = Gravity.END or Gravity.CENTER_VERTICAL }
            val item = setting(name, "")
            item.put(SeekBar(context).apply {
                contentDescription = name
                max = count
                progress = (value - start) / step
                progressTintList = ColorStateList.valueOf(green)
                thumbTintList = progressTintList
                setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                    override fun onProgressChanged(bar: SeekBar, position: Int, fromUser: Boolean) {
                        if (!fromUser) return
                        val next = start + position * step
                        output.text = "$next$unit"
                        save(next)
                        refresh()
                        action(Control.STYLE)
                    }
                    override fun onStartTrackingTouch(bar: SeekBar) {}
                    override fun onStopTrackingTouch(bar: SeekBar) {}
                })
            }, 330, 56)
            item.put(output, 110)
        }
        slider("Kích thước", 56, 4, 12, prefs.size, " dp") { prefs.size = it }
        slider("Độ trong suốt", 0, 5, 16, prefs.transparency, "%") { prefs.transparency = it }
        setting("Vị trí", "Kéo micro khi thử chạy nền").apply {
            put(preview)
            refresh()
            gap(32)
            put(button("Đặt lại", R.drawable.ui_rotate_ccw, { action(Control.RESET) }), h = 54)
        }
    }

    private fun LinearLayout.apps() {
        fun app(key: String, name: String, hint: String, image: Int, options: Array<String>) {
            val index = prefs.selection(key)
            val current = options[index]
            val note = if (key == "video") "Chỉ lưu lựa chọn, chưa hỗ trợ lệnh video"
                else "Lệnh thật vẫn dùng ${options.first()} trong bản thử này"
            val description = if (index == 0 && key != "video") hint else note
            setting(name, description, image).put(label("$current  ▾", 18).apply {
                background = shape(lift, 18)
                setPadding(px(18), 0, px(18), 0)
                tap("$name, $current") {
                    android.app.AlertDialog.Builder(host)
                        .setTitle("$name · $note")
                        .setSingleChoiceItems(options, index) { dialog, selected ->
                            prefs.select(key, selected)
                            dialog.dismiss()
                            drawPanel()
                        }
                        .setNegativeButton("Hủy", null)
                        .show()
                }
            }, h = 54)
        }
        app("maps", "Bản đồ", "Tìm địa điểm và dẫn đường", R.drawable.ui_map, arrayOf("Google Maps", "Vietmap Live"))
        app("music", "Âm nhạc", "Phát và điều khiển nhạc", R.drawable.ui_music_2, arrayOf("Spotify", "Nhạc trên máy"))
        app("video", "Video", "", R.drawable.ui_play, arrayOf("YouTube", "VLC"))
    }

    private fun LinearLayout.settings() {
        when (tab) {
            0 -> {
                toggle("Bật trợ lý", "Nhận lệnh tiếng Việt trên thiết bị", icons[0], prefs.enabled, Control.ENABLE)
                toggle("Câu đánh thức", "Nghe nền · Gọi trợ lý bằng giọng nói", R.drawable.ui_radio,
                    DriveTurns.background, Control.WAKE.takeIf { prefs.enabled })
                toggle("Phím vô lăng", "Dùng nút trợ lý trên xe", R.drawable.ui_steering_wheel,
                    prefs.enabled && prefs.wheel, Control.WHEEL.takeIf { prefs.enabled })
            }
            1 -> microphone()
            2 -> apps()
            3 -> {
                toggle("Quyền micro", "Cho phép nhận lệnh giọng nói", icons[1], record, Control.RECORD)
                toggle("Hiển thị trên ứng dụng khác", "Cho phép hiển thị micro nổi", icons[3], permission, Control.PERMISSION)
                toggle("Khởi động cùng box", "Chưa hỗ trợ trên bản thử", R.drawable.ui_settings, false, null)
                val version = context.packageManager.getPackageInfo(context.packageName, 0).versionName
                setting("Phiên bản", "Signapse Drive").put(label("Drive · $version"))
            }
        }
    }

    private fun content() = row(true).apply {
        gravity = Gravity.TOP
        put(row().apply {
            put(label(if (active) "Thử lệnh" else tabs[tab], 38))
            push()
            if (active) put(button("Hủy", 0, { action(Control.TALK) }), h = 54)
            else if (tab == 0 && prefs.enabled) {
                if (sample) {
                    put(button("Thử WAV", 0, { action(Control.SAMPLE) }), h = 54)
                    gap(16)
                }
                put(button(if (record) "Thử lệnh" else "Xem quyền", icons[1], {
                    if (record) action(Control.TALK) else { tab = 3; drawPanel() }
                }, primary = true), h = 54)
            } else if (tab == 2) put(button("Quyền nhạc", 0, { action(Control.MEDIA) }), h = 54)
        }, -1, 82)
        gap(22)
        put(row(true).apply {
            background = shape(surface, 25)
            setPadding(px(26), 0, px(26), 0)
            if (active) {
                gravity = Gravity.CENTER
                put(icon(R.drawable.ui_audio_lines), 84, 84)
                gap(24)
                put(label(status, 32))
                gap(12)
                put(label(detail, 20, muted, false))
            } else settings()
        }, -1, if (active) 393 else -2)
        if (!active && tab == 0 && prefs.enabled) {
            gap(12)
            put(ScrollView(context).apply {
                addView(label(detail, 18, muted, false).apply { accessibilityLiveRegion = ACCESSIBILITY_LIVE_REGION_POLITE })
            }, -1, 0, 1f)
        }
    }

    private fun drawPanel() {
        if (width == 0 || height == 0) return
        scale = minOf(width / 1280f, height / 720f)
        removeAllViews()
        setBackgroundColor(bg)
        val page = row(true).apply {
            gravity = Gravity.TOP
            put(header(), -1, 100)
            put(View(context).apply { setBackgroundColor(line) }, -1, 1)
            gap(35)
            put(row().apply {
                put(navigation(), 320, -1)
                gap(24)
                put(View(context).apply { setBackgroundColor(line) }, 1, -1)
                gap(44)
                put(content(), 0, -1, 1f)
            }, -1, 552)
        }
        addView(page, LayoutParams(px(1208), px(720), Gravity.CENTER))
    }
}
