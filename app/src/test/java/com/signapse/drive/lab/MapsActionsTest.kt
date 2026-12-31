package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe

class MapsActionsTest : StringSpec({
    val navigation = Verdict(Outcome.ACCEPT, "NAVIGATE", "hà nội")
    "launch, search and navigation stay distinct even when the target is offline or unchanged" {
        val requests = mutableListOf<Pair<String, String?>>()
        fun deliver(label: String, parameter: String, mock: Boolean = true) {
            val result = launchTarget(Verdict(Outcome.ACCEPT, label, parameter), mock, { true }) { target, uri ->
                { requests.add(target to uri) }
            }
            result.sent shouldBe true
            result.observed shouldBe false
        }
        deliver("OPEN_APP", "bản đồ")
        deliver("OPEN_APP", "spotify")
        deliver("SEARCH_PLACE", "trạm xăng")
        deliver("NAVIGATE", "hà nội")
        deliver("NAVIGATE", "A&B+#?=", false)
        deliver("OPEN_APP", "google maps", false)
        deliver("OPEN_APP", "spotify", false)
        requests shouldBe listOf(
            "com.signapse.mock.maps" to null,
            "com.signapse.mock.music" to null,
            "com.signapse.mock.maps" to "geo:0,0?q=tr%E1%BA%A1m%20x%C4%83ng",
            "com.signapse.mock.maps" to "google.navigation:q=h%C3%A0%20n%E1%BB%99i",
            "com.google.android.apps.maps" to "google.navigation:q=A%26B%2B%23%3F%3D",
            "com.google.android.apps.maps" to null,
            "com.spotify.music" to null
        )
    }
    "blocked, incomplete and unsupported requests never resolve an activity" {
        for (verdict in listOf(
            Verdict(Outcome.CONFIRM, "NAVIGATE", "hà nội"),
            Verdict(Outcome.ACCEPT, "NAVIGATE_HOME"),
            Verdict(Outcome.ACCEPT, "NAVIGATE"),
            Verdict(Outcome.ACCEPT, "SEARCH_PLACE", " "),
            Verdict(Outcome.ACCEPT, "OPEN_APP", "com.spotify.music"),
            Verdict(Outcome.ACCEPT, "CLOSE_APP", "spotify")
        )) {
            launchTarget(verdict, false, { true }) { _, _ -> error("Unexpected lookup") }.sent shouldBe false
        }
    }
    "cancel during lookup prevents launch" {
        var active = true
        val result = launchTarget(navigation, true, { active }) { _, _ ->
            active = false
            return@launchTarget { error("Unexpected launch") }
        }
        result.sent shouldBe false
    }
    "no handler or permission is a failure without fallback" {
        var attempts = 0
        launchTarget(navigation, true, { true }) { _, _ -> attempts++; null }.sent shouldBe false
        launchTarget(navigation, true, { true }) { _, _ ->
            { attempts++; throw SecurityException() }
        }.sent shouldBe false
        attempts shouldBe 2
    }
})
