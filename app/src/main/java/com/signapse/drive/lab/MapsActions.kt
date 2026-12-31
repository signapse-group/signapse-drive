package com.signapse.drive.lab

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import java.net.URLEncoder

internal fun mapsAction(context: Context, verdict: Verdict, mock: Boolean, active: () -> Boolean): Delivery =
    launchTarget(verdict, mock, active) { target, uri ->
        val pm = context.packageManager
        val intent = if (uri == null) {
            pm.getLaunchIntentForPackage(target) ?: return@launchTarget null
        } else {
            Intent(Intent.ACTION_VIEW, Uri.parse(uri)).setPackage(target)
        }
        if (intent.resolveActivity(pm)?.packageName != target) return@launchTarget null
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        return@launchTarget { context.startActivity(intent) }
    }

// Resolve before the last session check. Never retry with an unscoped intent.
internal fun launchTarget(
    verdict: Verdict, mock: Boolean, active: () -> Boolean,
    resolve: (target: String, uri: String?) -> (() -> Unit)?
): Delivery {
    if (verdict.outcome != Outcome.ACCEPT || !active()) return Delivery(false, "Phiên đã kết thúc")
    if (verdict.label == "NAVIGATE_HOME") return Delivery(false, "Chưa lưu địa chỉ nhà. Hãy nói rõ điểm đến")
    val parameter = verdict.parameter?.takeIf { it.isNotBlank() }
        ?: return Delivery(false, "Bạn nói lại đầy đủ lệnh nhé")
    val maps = if (mock) "com.signapse.mock.maps" else "com.google.android.apps.maps"
    val music = if (mock) "com.signapse.mock.music" else "com.spotify.music"
    val target = when (verdict.label) {
        "OPEN_APP" -> when (parameter) {
            "bản đồ", "google maps" -> maps
            "spotify" -> music
            else -> return Delivery(false, "Chưa hỗ trợ mở ứng dụng này")
        }
        "NAVIGATE", "SEARCH_PLACE" -> maps
        else -> return Delivery(false, "Chưa hỗ trợ lệnh này")
    }
    val query = URLEncoder.encode(parameter, "UTF-8").replace("+", "%20")
    val uri = when (verdict.label) {
        "NAVIGATE" -> "google.navigation:q=$query"
        "SEARCH_PLACE" -> "geo:0,0?q=$query"
        else -> null
    }
    val name = if (target == maps) "Maps" else "Spotify"
    val missing = Delivery(false, "Không tìm thấy $name hỗ trợ lệnh này")
    return try {
        val send = resolve(target, uri) ?: return missing
        if (!active()) return Delivery(false, "Phiên đã kết thúc")
        send()
        // Offline coverage and the selected destination are known only to Maps.
        val message = when (verdict.label) {
            "NAVIGATE" -> "Đã gửi yêu cầu dẫn đường. Chưa xác nhận lộ trình"
            "SEARCH_PLACE" -> "Đã gửi yêu cầu tìm địa điểm trên Maps"
            else -> "Đã gửi yêu cầu mở $name"
        }
        Delivery(true, message)
    } catch (_: ActivityNotFoundException) {
        missing
    } catch (_: SecurityException) {
        Delivery(false, "Android từ chối mở $name")
    }
}
