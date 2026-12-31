package com.signapse.drive.lab

import com.signapse.drive.intent.Decision as IntentDecision
import com.signapse.drive.intent.Evidence
import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe
import java.util.concurrent.CountDownLatch
import java.util.concurrent.FutureTask
import java.util.concurrent.TimeUnit

class SessionTest : StringSpec({
    fun session() = LabSession(7, Route.FILE, 100)
    fun speech(state: SpeechState = SpeechState.READY) = SpeechResult(7, Route.FILE, state, "mở nhạc")
    val ok = IntentDecision("PLAY_MUSIC", null, "candidate")
    "the shared intent evidence fixtures veto ambiguous destinations" {
        val stream = requireNotNull(Evidence::class.java.getResourceAsStream("/evidence-boundaries.csv"))
        val cases = stream.bufferedReader().use { it.readLines().drop(1) }
        cases.size shouldBe 18
        for (line in cases) {
            val fields = line.split(',')
            fields.size shouldBe 5
            val (text, label, parameter, reason, expected) = fields
            val decision = IntentDecision(label.ifEmpty { null }, parameter.ifEmpty { null }, reason)
            Evidence.supports(text, decision) shouldBe expected.toBooleanStrict()
        }
    }
    "a second decode may refuse but never promote an action" {
        val blocked = IntentDecision(null, null, "negative")
        checkEvidence("mở nhạc", blocked) { error("No retry") } shouldBe blocked
        for (text in listOf("đừng mở nhạc", "mở nhạc rồi tắt nhạc", "mở nhạc không?", "mở cửa")) {
            checkEvidence(text, ok) { error("Unsupported text") }.label shouldBe null
        }
        checkEvidence("mở nhạc", ok) { false }.reason shouldBe "disagreement"
        checkEvidence("mở nhạc", ok) { true } shouldBe ok
        val wrongSlot = IntentDecision("NAVIGATE", "đà nẵng", "candidate")
        checkEvidence("chỉ đường đến Hà Nội", wrongSlot) { true }.label shouldBe null
        checkEvidence("dừng nhạc", IntentDecision("PAUSE", null, "candidate")) { true }.label shouldBe null
    }
    "upstream vetoes skip the model" {
        for (state in SpeechState.entries.filter { it != SpeechState.READY }) {
            val verdict = session().resolve(speech(state), { 0 }) { error("Unexpected inference") }
            verdict.outcome shouldBe if (state == SpeechState.CONFIRM) Outcome.CONFIRM else Outcome.REJECT
        }
        session().resolve(SpeechResult(7, Route.FILE, SpeechState.READY, " "), { 0 }) {
            error("Blank transcript")
        }.outcome shouldBe Outcome.REJECT
    }
    "a microphone trial cannot consume a file result and keeps ambiguous speech blocked" {
        val trial = LabSession(7, Route.MIC, 100)
        trial.resolve(speech(), { 10 }) { error("Wrong activation") }.outcome shouldBe Outcome.STALE
        val uncertain = SpeechResult(7, Route.MIC, SpeechState.CONFIRM, "dừng nhạc")
        trial.resolve(uncertain, { 11 }) { error("No inference") }.outcome shouldBe Outcome.CONFIRM
        trial.resolve(SpeechResult(7, Route.MIC, SpeechState.READY, "mở nhạc"),
            { 12 }) { error("Already consumed") }.outcome shouldBe Outcome.STALE
    }
    "expired, cancelled, stale and duplicated results cannot act" {
        val s = session()
        for (other in listOf(SpeechResult(6, Route.FILE, SpeechState.READY, "a"),
                SpeechResult(7, Route.WAKE, SpeechState.READY, "a"))) {
            s.resolve(other, { 0 }) { error("Unexpected inference") }.outcome shouldBe Outcome.STALE
        }
        s.resolve(speech(), { 99 }) { ok }.outcome shouldBe Outcome.ACCEPT
        s.resolve(speech(), { 99 }) { error("Duplicate") }.outcome shouldBe Outcome.STALE
        session().resolve(speech(), { 100 }) { error("Expired") }.outcome shouldBe Outcome.EXPIRED
        val c = session()
        c.cancel()
        c.resolve(speech(), { 10 }) { error("Cancelled") }.outcome shouldBe Outcome.CANCELLED
    }
    "late model results respect cancellation and deadlines" {
        val s = session()
        s.resolve(speech(), { 0 }) { s.cancel(); ok }.outcome shouldBe Outcome.CANCELLED
        var now = 10L
        session().resolve(speech(), { now }) { now = 101; ok }.outcome shouldBe Outcome.EXPIRED
    }
    "a concurrent callback cannot infer twice while cancellation can still win" {
        val s = session()
        val entered = CountDownLatch(1)
        val allow = CountDownLatch(1)
        val task = FutureTask {
            s.resolve(speech(), { 10 }) {
                entered.countDown()
                check(allow.await(5, TimeUnit.SECONDS))
                ok
            }
        }
        Thread(task).start()
        try {
            entered.await(5, TimeUnit.SECONDS) shouldBe true
            s.resolve(speech(), { 11 }) { error("Duplicated inference") }.outcome shouldBe Outcome.STALE
            s.cancel()
        } finally { allow.countDown() }
        task.get(5, TimeUnit.SECONDS).outcome shouldBe Outcome.CANCELLED
    }
    "intent vetoes and parameters survive the handoff" {
        for (blocked in listOf(IntentDecision(null, null, "candidate"), IntentDecision("CANCEL", null, "candidate"),
                IntentDecision("NEGATE", null, "candidate"), IntentDecision("OUT_OF_SCOPE", null, "candidate"),
                IntentDecision("PAUSE", null, "negative"), IntentDecision(null, null, "low_margin"))) {
            session().resolve(speech(), { 0 }) { blocked }.outcome shouldBe Outcome.REJECT
        }
        session().resolve(speech(), { 0 }) { IntentDecision(null, null, "ambiguous") }.outcome shouldBe Outcome.CONFIRM
        session().resolve(speech(), { 0 }) { IntentDecision("NAVIGATE", "hà nội", "candidate") }
            .parameter shouldBe "hà nội"
    }
})
