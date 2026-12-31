package com.signapse.drive.lab

import android.app.NotificationManager
import android.app.SearchManager
import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaMetadata
import android.media.session.MediaController
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.MediaStore
import android.service.notification.NotificationListenerService

// Only the component identity is needed by getActiveSessions. No notification handlers.
class MediaAccess : NotificationListenerService()

internal class VoiceFocus(context: Context, private val lost: () -> Unit = {}) {
    private val audio = context.getSystemService(AudioManager::class.java)
    private var current: AudioFocusRequest? = null

    fun acquire(): Boolean {
        release()
        val manager = audio ?: return false
        lateinit var request: AudioFocusRequest
        request = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
            .setAudioAttributes(AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ASSISTANT)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
            .setOnAudioFocusChangeListener({ change ->
                if (change < 0 && current === request) {
                    release()
                    lost()
                }
            }, Handler(Looper.getMainLooper())).build()
        if (runCatching { manager.requestAudioFocus(request) }.getOrNull() !=
            AudioManager.AUDIOFOCUS_REQUEST_GRANTED) return false
        current = request
        return true
    }

    fun release() {
        val request = current ?: return
        current = null
        runCatching { audio?.abandonAudioFocusRequest(request) }
    }
}

private const val SPOTIFY_PLAYER = "com.spotify.music"
private const val TEST_PLAYER = "com.signapse.mock.music"

internal enum class MediaOp(val action: Long) {
    PLAY(PlaybackState.ACTION_PLAY), PAUSE(PlaybackState.ACTION_PAUSE),
    NEXT(PlaybackState.ACTION_SKIP_TO_NEXT), PREVIOUS(PlaybackState.ACTION_SKIP_TO_PREVIOUS),
    PLAY_QUERY(PlaybackState.ACTION_PLAY_FROM_SEARCH), SEARCH(0)
}

internal fun mediaOp(verdict: Verdict): MediaOp? {
    if (verdict.outcome != Outcome.ACCEPT) return null
    val query = verdict.parameter
    if (query != null) {
        if (query.isBlank() || query.length > 256 || query.any { it.isISOControl() }) return null
        return when (verdict.label) {
            "PLAY_MUSIC" -> MediaOp.PLAY_QUERY
            "SEARCH_MUSIC" -> MediaOp.SEARCH
            else -> null
        }
    }
    return when (verdict.label) {
        "PLAY_MUSIC" -> MediaOp.PLAY
        "PAUSE" -> MediaOp.PAUSE
        "NEXT" -> MediaOp.NEXT
        "PREVIOUS" -> MediaOp.PREVIOUS
        else -> null
    }
}

internal fun MediaOp.ready(state: Int, actions: Long): Boolean =
    actions and action != 0L && when (this) {
        MediaOp.PLAY -> state == PlaybackState.STATE_PAUSED || state == PlaybackState.STATE_STOPPED
        MediaOp.PLAY_QUERY -> true
        else -> state == PlaybackState.STATE_PLAYING
    }

internal fun MediaOp.confirmation(state: Int?, before: String?, after: String?,
                                  query: String?, title: String?): String? {
    if (this == MediaOp.PAUSE && state == PlaybackState.STATE_PAUSED) return "Đã tạm dừng nhạc"
    if (state != PlaybackState.STATE_PLAYING) return null
    if (this == MediaOp.PLAY) return "Nhạc đang phát"
    if (before.isNullOrBlank() || after.isNullOrBlank() || before == after) return null
    return when (this) {
        MediaOp.NEXT, MediaOp.PREVIOUS -> "Đã đổi bài và đang phát"
        MediaOp.PLAY_QUERY -> if (query != null && query.equals(title, true))
            "Đang phát bài có tên khớp yêu cầu" else null
        else -> null
    }
}

private fun MediaController.track() = metadata?.getString(MediaMetadata.METADATA_KEY_MEDIA_ID)

internal fun <T> selectPlayer(choices: List<T>, playing: (T) -> Boolean): T? =
    choices.filter(playing).ifEmpty { choices }.singleOrNull()

// A missing launcher does not prove the package is absent. VLC may also
// supply a session, so only check the primary launcher after session lookup.
internal fun noMediaSession(mock: Boolean, canLaunch: (String) -> Boolean): Delivery {
    val name = if (mock) "Mock Music" else "Spotify"
    val available = canLaunch(if (mock) TEST_PLAYER else SPOTIFY_PLAYER)
    return Delivery(false, if (available) "Chưa có phiên nhạc. Hãy mở $name và phát một bài"
        else "Chưa có phiên nhạc. Không tìm thấy cách mở $name")
}

private fun sendQuery(context: Context, player: String, op: MediaOp, query: String,
                      active: () -> Boolean): Delivery {
    fun supported(intent: Intent) = intent.setPackage(player).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        .takeIf { it.resolveActivity(context.packageManager)?.packageName == player }
    val play = if (op == MediaOp.PLAY_QUERY)
        supported(Intent(MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH)
            .putExtra(SearchManager.QUERY, query)) else null
    val intent = play ?: supported(Intent(Intent.ACTION_SEARCH).putExtra(SearchManager.QUERY, query))
        ?: supported(Intent(Intent.ACTION_VIEW, Uri.parse("spotify:search:${Uri.encode(query)}")))
        ?: return Delivery(false, "Không có trình phát hỗ trợ tìm nhạc")
    if (!active()) return Delivery(false, "Phiên đã kết thúc")
    context.startActivity(intent)
    return Delivery(true, if (play != null) "Đã gửi yêu cầu phát, chưa xác nhận bài hát"
        else "Chỉ gửi tìm kiếm, chưa yêu cầu phát")
}

internal fun mediaAction(context: Context, verdict: Verdict, mock: Boolean,
                         active: () -> Boolean, complete: (Delivery) -> Unit) {
    fun refuse(reason: String) = complete(Delivery(false, reason))
    val op = mediaOp(verdict) ?: return refuse("Bạn nói lại lệnh nhạc nhé")
    val query = verdict.parameter
    val player = if (mock) TEST_PLAYER else SPOTIFY_PLAYER
    val access = ComponentName(context, MediaAccess::class.java)
    val sessions = context.getSystemService(MediaSessionManager::class.java)
    val notifications = context.getSystemService(NotificationManager::class.java)
    fun controllers(): List<MediaController>? {
        if (notifications?.isNotificationListenerAccessGranted(access) != true) return null
        return sessions?.getActiveSessions(access)?.filter {
            it.packageName == player || (!mock && query == null && it.packageName == "org.videolan.vlc")
        }
    }
    fun select(choices: List<MediaController>) = selectPlayer(choices) {
        it.playbackState?.state == PlaybackState.STATE_PLAYING
    }
    val pending = Delivery(true, "Đã gửi lệnh nhạc, chưa xác nhận kết quả")
    try {
        if (op == MediaOp.SEARCH) return complete(sendQuery(context, player, op, requireNotNull(query), active))
        val choices = controllers()
        if (query != null && choices.isNullOrEmpty())
            return complete(sendQuery(context, player, op, query, active))
        if (choices == null) return refuse("Cần quyền truy cập thông báo để điều khiển phiên nhạc")
        if (choices.isEmpty()) return complete(noMediaSession(mock) {
            context.packageManager.getLaunchIntentForPackage(it) != null
        })
        val first = select(choices) ?: return refuse("Hãy chọn một trình phát nhạc")
        val before = first.track()
        val target = select(controllers().orEmpty())?.takeIf {
            it.sessionToken == first.sessionToken && it.track() == before
        }
            ?: return refuse("Phiên nhạc đã thay đổi")
        val state = target.playbackState ?: return refuse("Chưa rõ trạng thái trình phát")
        if (!op.ready(state.state, state.actions)) {
            if (query != null) return complete(sendQuery(context, player, op, query, active))
            return refuse("Trình phát chưa sẵn sàng cho lệnh này")
        }
        val controls = target.transportControls
        if (!active()) return refuse("Phiên đã kết thúc")
        when (op) {
            MediaOp.PLAY -> controls.play()
            MediaOp.PLAY_QUERY -> controls.playFromSearch(requireNotNull(query), null)
            MediaOp.PAUSE -> controls.pause()
            MediaOp.NEXT -> controls.skipToNext()
            MediaOp.PREVIOUS -> controls.skipToPrevious()
            MediaOp.SEARCH -> error("Search uses an intent")
        }
        val main = Handler(Looper.getMainLooper())
        val deadline = SystemClock.elapsedRealtime() + 1500
        fun observe() {
            if (!active() || SystemClock.elapsedRealtime() >= deadline) return complete(pending)
            val confirmation = try {
                val same = controllers()?.singleOrNull { it.sessionToken == target.sessionToken }
                    ?: return complete(pending)
                val info = same.metadata
                op.confirmation(same.playbackState?.state, before,
                    info?.getString(MediaMetadata.METADATA_KEY_MEDIA_ID), query,
                    info?.getString(MediaMetadata.METADATA_KEY_TITLE))
            } catch (_: RuntimeException) {
                return complete(pending)
            }
            if (confirmation == null) main.postDelayed(::observe, 150)
            else complete(Delivery(true, confirmation, true))
        }
        main.postDelayed(::observe, 100)
    } catch (_: SecurityException) {
        refuse("Không được phép điều khiển nhạc")
    } catch (_: ActivityNotFoundException) {
        refuse("Không tìm thấy trình phát")
    }
}
