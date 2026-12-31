package com.signapse.drive.lab

import android.media.session.PlaybackState
import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe

class MediaActionsTest : StringSpec({
    "no session distinguishes a missing Spotify launcher from an idle player" {
        for (available in listOf(false, true)) {
            val result = noMediaSession(mock = false) { target ->
                target shouldBe "com.spotify.music"
                available
            }
            result.sent shouldBe false
            result.observed shouldBe false
            result.message.contains("Hãy mở Spotify") shouldBe available
            result.message.contains("Không tìm thấy") shouldBe !available
        }
    }
    "mock diagnostics never look up Spotify" {
        val result = noMediaSession(mock = true) { target ->
            target shouldBe "com.signapse.mock.music"
            false
        }
        result.sent shouldBe false
        result.message.contains("Mock Music") shouldBe true
    }
    "only an accepted complete media command can be sent" {
        Outcome.values().filter { it != Outcome.ACCEPT }.forEach {
            mediaOp(Verdict(it, "PLAY_MUSIC")) shouldBe null
        }
        mediaOp(Verdict(Outcome.ACCEPT, "PAUSE", "x")) shouldBe null
        mediaOp(Verdict(Outcome.ACCEPT, "SEARCH_MUSIC")) shouldBe null
        mediaOp(Verdict(Outcome.ACCEPT, "PLAY_MUSIC", " ")) shouldBe null
        mediaOp(Verdict(Outcome.ACCEPT, "PLAY_MUSIC")) shouldBe MediaOp.PLAY
        mediaOp(Verdict(Outcome.ACCEPT, "PLAY_MUSIC", "abc")) shouldBe MediaOp.PLAY_QUERY
        mediaOp(Verdict(Outcome.ACCEPT, "SEARCH_MUSIC", "abc")) shouldBe MediaOp.SEARCH
    }
    val playing = PlaybackState.STATE_PLAYING
    val paused = PlaybackState.STATE_PAUSED
    "prefer one playing session but never choose by list order on ambiguity" {
        selectPlayer(listOf(paused, playing)) { it == playing } shouldBe playing
        selectPlayer(listOf(playing, playing)) { it == playing } shouldBe null
        selectPlayer(listOf(paused, paused)) { it == playing } shouldBe null
        selectPlayer(listOf(paused)) { it == playing } shouldBe paused
    }
    "require supported control and correct starting state" {
        MediaOp.PAUSE.ready(playing, PlaybackState.ACTION_PLAY) shouldBe false
        MediaOp.PAUSE.ready(paused, PlaybackState.ACTION_PAUSE) shouldBe false
        MediaOp.PAUSE.ready(playing, PlaybackState.ACTION_PAUSE) shouldBe true
        MediaOp.PLAY.ready(paused, PlaybackState.ACTION_PLAY) shouldBe true
        MediaOp.PLAY.ready(playing, PlaybackState.ACTION_PLAY) shouldBe false
    }
    "require changed known media ID and active playback to confirm skip" {
        for (op in listOf(MediaOp.NEXT, MediaOp.PREVIOUS)) {
            op.confirmation(playing, "1", "1", null, null) shouldBe null
            op.confirmation(playing, null, "2", null, null) shouldBe null
            op.confirmation(paused, "1", "2", null, null) shouldBe null
            (op.confirmation(playing, "1", "2", null, null) != null) shouldBe true
        }
    }
    "a search, wrong title or unchanged player does not prove playback" {
        MediaOp.SEARCH.confirmation(playing, "1", "2", "abc", "abc") shouldBe null
        MediaOp.PLAY_QUERY.confirmation(playing, "1", "2", "abc", "xyz") shouldBe null
        MediaOp.PLAY_QUERY.confirmation(playing, "1", "1", "abc", "abc") shouldBe null
        (MediaOp.PLAY_QUERY.confirmation(playing, "1", "2", "abc", "ABC") != null) shouldBe true
        MediaOp.PAUSE.confirmation(playing, "1", "1", null, null) shouldBe null
        MediaOp.PLAY.confirmation(paused, "1", "1", null, null) shouldBe null
    }
})
