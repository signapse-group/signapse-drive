package com.signapse.drive.lab

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.hardware.display.DisplayManager
import android.provider.Settings
import android.view.Display
import android.view.Gravity
import android.view.MotionEvent
import android.view.ViewConfiguration
import android.view.WindowInsets
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.widget.ImageButton
import android.widget.Toast
import kotlin.math.roundToInt

/** Main-thread only. Owns a small window, never an Activity or an audio session. */
internal object FloatingMic {
    private const val PREFS = "mic_position"
    private const val NIGHT = 0xFF12D6B1.toInt()
    private const val DAY = 0xFF00D1A0.toInt()
    private const val INK = 0xFF061D2C.toInt()
    private const val RIM = 0xFFEAFDF8.toInt()
    private const val WARNING = 0xFFFFC47B.toInt()

    enum class State(val icon: Int, val label: Int, val color: Int) {
        IDLE(R.drawable.ic_overlay_mic, R.string.floating_open, NIGHT),
        PREPARING(R.drawable.ic_overlay_radio, R.string.floating_prepare, android.graphics.Color.WHITE),
        LISTENING(R.drawable.ic_overlay_audio, R.string.floating_listen, INK),
        PROCESSING(R.drawable.ic_overlay_radio, R.string.floating_process, android.graphics.Color.WHITE),
        ERROR(R.drawable.ic_overlay_alert, R.string.floating_error, WARNING)
    }

    private var button: Handle? = null
    private var current = State.IDLE
    val visible get() = button != null

    // As in the prototype, opacity is the slider's percentage of transparency.
    fun customize(context: Context, size: Int, opacity: Int, dark: Boolean, reset: Boolean = false) {
        val edit = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putInt("size", size.coerceIn(56, 104))
            .putInt("opacity", opacity.coerceIn(0, 80))
            .putBoolean("dark", dark)
        if (reset) edit.remove("x").remove("y")
        edit.apply()
        button?.refresh()
    }

    fun show(context: Context): Boolean {
        val app = context.applicationContext
        if (!Settings.canDrawOverlays(app)) {
            hide()
            return false
        }
        button?.let { it.render(); return true }
        val display = app.getSystemService(DisplayManager::class.java)
            .getDisplay(Display.DEFAULT_DISPLAY) ?: return false
        val window = app.createWindowContext(display, LayoutParams.TYPE_APPLICATION_OVERLAY, null)
        return try {
            button = Handle(window).apply { attach() }
            true
        } catch (_: WindowManager.BadTokenException) {
            false
        } catch (_: SecurityException) {
            false
        }
    }

    fun hide() {
        val old = button ?: return
        button = null
        old.detach()
    }

    fun state(value: State) {
        if (current == value) return
        current = value
        button?.render()
    }

    fun setListening(active: Boolean) = state(if (active) State.LISTENING else State.IDLE)

    private class Handle(context: Context) : ImageButton(context) {
        private val wm = context.getSystemService(WindowManager::class.java)
        private val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        private val slop = ViewConfiguration.get(context).scaledTouchSlop
        private val bars = WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout()
        private val params = LayoutParams(
            dp(80), dp(80), LayoutParams.TYPE_APPLICATION_OVERLAY,
            LayoutParams.FLAG_NOT_FOCUSABLE or LayoutParams.FLAG_NOT_TOUCH_MODAL,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.LEFT
            setFitInsetsTypes(bars)
            isFitInsetsIgnoringVisibility = true
        }
        private var maxX = 0
        private var maxY = 0
        private var minX = 0
        private var minY = 0
        private var downX = 0f
        private var downY = 0f
        private var originX = 0
        private var originY = 0
        private var moving = false

        private fun dp(value: Int) = (value * resources.displayMetrics.density).roundToInt()

        fun attach() {
            refresh()
            setOnClickListener {
                try {
                    context.startActivity(DriveActivity.talkIntent(context).apply {
                        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                    })
                } catch (_: SecurityException) {
                    Toast.makeText(context, R.string.floating_failed, Toast.LENGTH_SHORT).show()
                }
            }
            wm.addView(this, params)
        }

        fun detach() = wm.removeViewImmediate(this)

        fun refresh() {
            val diameter = dp(prefs.getInt("size", 80))
            params.width = diameter
            params.height = diameter
            params.alpha = 1f - prefs.getInt("opacity", 10) / 100f
            restorePosition()
            render()
            if (isAttachedToWindow) wm.updateViewLayout(this, params)
        }

        fun render() {
            val missing = current == State.IDLE &&
                context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED
            val listening = current == State.LISTENING
            val fill = when {
                missing -> WARNING
                current == State.IDLE && !prefs.getBoolean("dark", true) -> DAY
                else -> current.color
            }
            setImageResource(if (missing) R.drawable.ic_overlay_off else current.icon)
            scaleType = ScaleType.FIT_CENTER
            setColorFilter(if (listening) NIGHT else INK)
            contentDescription = context.getString(if (missing) R.string.overlay_need_mic else current.label)
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(fill)
                setStroke(dp(3), if (listening) NIGHT else RIM)
            }
            val pad = (params.width * .265f).roundToInt()
            setPadding(pad, pad, pad, pad)
        }

        private fun restorePosition() {
            val metrics = wm.currentWindowMetrics
            val inset = metrics.windowInsets.getInsetsIgnoringVisibility(bars)
            maxX = (metrics.bounds.width() - inset.left - inset.right - params.width).coerceAtLeast(0)
            maxY = (metrics.bounds.height() - inset.top - inset.bottom - params.height).coerceAtLeast(0)
            minX = minOf(dp(12), maxX / 2)
            minY = minOf(dp(12), maxY / 2)
            // Match the prototype's (1144, 312) anchor on a 1280 × 720 display.
            val x = if (prefs.contains("x")) prefs.getFloat("x", 1f) * maxX
                else metrics.bounds.width() * (1144f / 1280) - inset.left
            val y = if (prefs.contains("y")) prefs.getFloat("y", .5f) * maxY
                else metrics.bounds.height() * (312f / 720) - inset.top
            params.x = x.roundToInt().coerceIn(minX, maxX - minX)
            params.y = y.roundToInt().coerceIn(minY, maxY - minY)
        }

        override fun onConfigurationChanged(newConfig: Configuration) {
            super.onConfigurationChanged(newConfig)
            refresh()
        }

        override fun performClick(): Boolean = super.performClick()

        override fun onTouchEvent(event: MotionEvent): Boolean {
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downX = event.rawX
                    downY = event.rawY
                    originX = params.x
                    originY = params.y
                    moving = false
                }
                MotionEvent.ACTION_MOVE, MotionEvent.ACTION_UP -> {
                    val dx = event.rawX - downX
                    val dy = event.rawY - downY
                    if (dx * dx + dy * dy > slop * slop) moving = true
                    if (moving) {
                        params.x = (originX + dx.roundToInt()).coerceIn(minX, maxX - minX)
                        params.y = (originY + dy.roundToInt()).coerceIn(minY, maxY - minY)
                        wm.updateViewLayout(this, params)
                    }
                    if (event.actionMasked == MotionEvent.ACTION_UP) {
                        if (moving) prefs.edit()
                            .putFloat("x", params.x.toFloat() / maxX.coerceAtLeast(1))
                            .putFloat("y", params.y.toFloat() / maxY.coerceAtLeast(1))
                            .apply()
                        else performClick()
                    }
                }
                MotionEvent.ACTION_CANCEL -> {
                    restorePosition()
                    wm.updateViewLayout(this, params)
                }
            }
            return true
        }
    }
}
