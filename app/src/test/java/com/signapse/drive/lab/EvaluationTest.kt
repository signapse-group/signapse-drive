package com.signapse.drive.lab

import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe
import io.kotest.assertions.throwables.shouldThrow
import java.io.File
import java.nio.file.Files

class EvaluationTest : StringSpec({
    "a clarification needs two full matching transcriptions and cannot ignore rival words" {
        val raw = FloatArray(9600) { .15f }
        val original = raw.copyOf()
        val phrase = normalizedWords("dừng nhạc")
        val possible = listOf(listOf("nhạc"))
        var used: FloatArray? = null
        clarifyPause(raw, possible) {
            used = it
            it.size shouldBe 3200 + 2*raw.size
            it.copyOfRange(3200, 3200+raw.size).contentEquals(raw) shouldBe true
            it.copyOfRange(3200+raw.size, it.size).contentEquals(raw) shouldBe true
            phrase + phrase
        } shouldBe phrase
        used!!.all { it == 0f } shouldBe true
        raw.contentEquals(original) shouldBe true
        clarifyPause(raw, possible) { phrase } shouldBe null
        clarifyPause(raw, possible) { phrase + normalizedWords("rừng nhạc") } shouldBe null
        for (rival in listOf("rừng nhạc", "dùng nhạc", "đừng nhạc", "không nhạc", "nghe nhạc",
                "mở nhạc", "tắt nhạc", "dừng nhạt", "dừng xe", "đừng dừng nhạc", "tắt tivi", "dừng nhạc rồi")) {
            clarifyPause(raw, possible + listOf(normalizedWords(rival))) { error("retry forbidden") } shouldBe null
        }
        clarifyPause(raw, listOf(phrase)) { error("no redundant pass") } shouldBe null
        clarifyPause(FloatArray(32001), possible) { error("too long") } shouldBe null
    }

    "CPU provider uses a fixed private option and removes it on success and failure" {
        val dir = Files.createTempDirectory("provider").toFile()
        try {
            withCpuProvider(dir, false) { it } shouldBe "cpu"
            withCpuProvider(dir, true) { name ->
                name.startsWith("cpu:") shouldBe true
                val file = File(name.removePrefix("cpu:"))
                requireNotNull(file.parentFile).canonicalFile shouldBe dir.canonicalFile
                file.readText() shouldBe "EnableCpuMemArena=0\n"
            }
            dir.listFiles()!!.size shouldBe 0
            shouldThrow<IllegalStateException> {
                withCpuProvider(dir, true) { error("failed model load") }
            }
            dir.listFiles()!!.size shouldBe 0
        } finally {
            dir.delete()
        }
    }

    "repeat verification must hear every word twice and preserve the original" {
        val raw = FloatArray(24000)
        raw.fill(.1f, 6000, 16000)
        val saved = raw.copyOf()
        val off = normalizedWords("tắt nhạc")
        val uncertain = normalizedWords("tất nhạc")
        var attempts = 0
        repeatPause(raw, listOf(uncertain, uncertain)) { samples ->
            if (++attempts == 2) {
                samples.size shouldBe 3200 + 2*raw.size
                samples.copyOfRange(3200, 3200 + raw.size).contentEquals(raw) shouldBe true
                samples.copyOfRange(3200 + raw.size, samples.size).contentEquals(raw) shouldBe true
            }
            off + off
        } shouldBe off
        attempts shouldBe 2
        raw.contentEquals(saved) shouldBe true
        repeatPause(raw, listOf(off, uncertain)) { off } shouldBe null
        repeatPause(raw, listOf(off, uncertain)) { off + normalizedWords("mở nhạc") } shouldBe null
        attempts = 0
        repeatPause(raw, listOf(uncertain, uncertain)) {
            if (++attempts == 1) off + off else uncertain + uncertain
        } shouldBe null
    }
    "repeat verification fails closed on competing words, excessive length or a missing view" {
        val raw = FloatArray(48000)
        raw[8000] = .1f
        val stop = normalizedWords("tắt nhạc")
        for (phrase in listOf("đừng tắt nhạc", "tắc nhạc", "tác nhạc", "tắt nhà", "tắt nhạt", "tắt nhật",
                "tập nhạc", "tìm nhạc", "tắt tivi", "mở nhạc", "dừng nhạc", "nhạc", "không nhạc")) {
            val words = normalizedWords(phrase)
            mayRecheckPause(words) shouldBe false
            repeatPause(raw, listOf(stop, words)) { error("Rival") } shouldBe null
        }
        val other = normalizedWords("tất nhạc")
        repeatPause(raw, listOf(other)) { error("Only one view") } shouldBe null
        repeatPause(raw, listOf(other, other)) { error("Repeated input too long") } shouldBe null
        repeatPause(raw, listOf(stop, stop)) { error("Already agrees") } shouldBe null
        repeatPause(FloatArray(16000) { .3f }, listOf(other, other)) { error("Same waveform") } shouldBe null
    }
    "the compact first pass only removes quiet tails from longer single segments" {
        val full = FloatArray(64000)
        full[1] = 0.01f
        full[30000] = 0.6f
        val edge = Endpoint(1, 40000, 29000, 2000)
        val compact = firstPass(full, Profile.COMPACT, edge)
        compact.size shouldBe 33201
        compact[1] shouldBe full[1]
        (firstPass(full, Profile.STABLE, edge) === full) shouldBe true
        (firstPass(full, Profile.COMPACT, edge.copy(segments=2)) === full) shouldBe true
        (firstPass(full, Profile.COMPACT, edge.copy(segments=0)) === full) shouldBe true
        firstPass(full.copyOf(32000), Profile.COMPACT, edge).size shouldBe 32000
        full[63000] = 0.01f
        (firstPass(full, Profile.COMPACT, edge) === full) shouldBe true
    }
    "each streaming export gets its tested right context" {
        finalPadding("vi-c16") shouldBe 7200
        finalPadding("vi-c32") shouldBe 15360
    }
    "two verbatim recognitions are required and a competing verb or negation vetoes the vote" {
        val stop = normalizedWords("tắt nhạc")
        val other = normalizedWords("tắc nhạc")
        stablePair(stop) { it shouldBe 200; stop } shouldBe stop
        stablePair(stop) { if (it == 200) other else stop } shouldBe stop
        stablePair(other) { stop } shouldBe stop
        stablePair(other) { if (it == 200) stop else normalizedWords("tát nhạc") } shouldBe null
        for (bad in listOf("đừng tắt nhạc", "mở nhạc", "không nhạc", "dừng nhạc", "tắt tivi", "tắt nhạc đi")) {
            stablePair(stop) { it shouldBe 200; normalizedWords(bad) } shouldBe null
        }
        for (bad in listOf("đừng nhạc", "không nhạc", "dừng nhạc")) {
            stablePair(normalizedWords(bad)) { error("Blocked input") } shouldBe null
        }
    }
    "word distance counts insertions deletions and substitutions" {
        val ref = normalizedWords("ĐỪNG mở nhạc!")
        edits(ref, normalizedWords("mở nhạc")) shouldBe 1
        edits(ref, normalizedWords("đừng mở bản đồ")) shouldBe 2
        edits(ref, emptyList()) shouldBe 3
        edits(emptyList(), ref) shouldBe 3
        edits(ref, normalizedWords("Đừng... MỞ  NHẠC")) shouldBe 0
    }
    "canonical accents remain significant" {
        normalizedWords("hà") shouldBe normalizedWords("Hà")
        edits(normalizedWords("nhạc"), normalizedWords("nhạt")) shouldBe 1
    }
    "padding only affects short utterances without dropping any audio" {
        val short = FloatArray(32000) { 1f }
        Profile.BASE.prepare(short).size shouldBe 32000
        val padded = Profile.PAD.prepare(short)
        padded.size shouldBe 35200
        padded.take(3200).all { it == 0f } shouldBe true
        padded.drop(3200).all { it == 1f } shouldBe true
        Profile.BEAM.prepare(FloatArray(32001)).size shouldBe 32001
    }
    "100 ms preserves the entire utterance and skips long inputs" {
        Profile.ALIGN300.prepare(FloatArray(80000)).size shouldBe 84800
        Profile.ALIGN300.prepare(FloatArray(80001)).size shouldBe 80001
        val audio = FloatArray(32000) { it.toFloat() }
        val padded = Profile.PAD100.prepare(audio)
        padded.size shouldBe 33600
        padded.take(1600).all { it == 0f } shouldBe true
        padded.copyOfRange(1600, padded.size).contentEquals(audio) shouldBe true
        val long = FloatArray(32001)
        (Profile.PAD100.prepare(long) === long) shouldBe true
    }
    "a music hint cannot override a command, negation or longer phrase" {
        for (text in listOf("", "đừng nhạc", "KHÔNG, mở", "chưa phát", "đừng dừng nhạc",
            "đơn dừng nhạc", "mở âm nhạc", "mở nhạc", "bài tiếp", "dừng nhạc")) {
            retryMusic(text, 10000) { error("Unexpected extra decode") } shouldBe false
        }
        retryMusic("nhạc", 32001) { error("Long input") } shouldBe false
        for (alternate in listOf("nhạc", "đừng nhạc", "đừng mở nhạc", "dường như")) {
            retryMusic("nhạc", 12000) { alternate } shouldBe false
        }
        retryMusic("nhạc", 12000) { "từ nhạc" } shouldBe true
        classify("nhạc") shouldBe Action.REJECT
    }
    "a hint alone cannot authorize stopping music" {
        val bad = listOf("đừng tắt nhạc", "không nhạc", "tắt tivi", "thôi nhạc", "tắt nhạc rồi")
        for (first in bad) recheckOff(first, "tắt nhạc") { error("No retry") } shouldBe false
        recheckOff("tắc nhạc", "tắt nhạc") { "tắc nhạc" } shouldBe false
        recheckOff("tắc nhạc", "tắt nhạc") { if (it == 40) "đừng tắt nhạc" else "tắt nhạc" } shouldBe false
        recheckOff("tắc nhạc", "tắt nhạc") { if (it == 40) "mở nhạc" else "tắt nhạc" } shouldBe false
        recheckOff("tắc nhạc", "tắt nhạc") { "TẮT NHẠC!" } shouldBe true
        decide("dừng nhạc", Profile.RECHECK).confirm shouldBe true
        decide("tắt nhạc", Profile.RECHECK, hinted = true).confirm shouldBe true
    }
    "short speech retains boundary context and never mutates the first pass" {
        val raw = FloatArray(48000)
        shortSpeech(raw) shouldBe null
        raw[12000] = -0.5f
        raw[20000] = 0.1f
        val speech = requireNotNull(shortSpeech(raw))
        speech.size shouldBe 13601
        speech[2400] shouldBe -0.5f
        raw[12000] shouldBe -0.5f
        raw[44000] = 0.5f
        shortSpeech(raw) shouldBe null
    }
    "tail probe keeps later speech, context and uncertain endpoints" {
        val raw = FloatArray(32000)
        tailLimit(raw, 1, 8000) shouldBe raw.size
        raw[1000] = 0.7f
        tailLimit(raw, 1, 8000) shouldBe 11200
        tailLimit(raw, 0, 8000) shouldBe raw.size
        tailLimit(raw, 2, 8000) shouldBe raw.size
        raw[15999] = -0.1f
        tailLimit(raw, 1, 8000) shouldBe 19200
        raw[30000] = 0.1f
        tailLimit(raw, 1, 8000) shouldBe raw.size
    }
    "no broad command aliases when negation can be dropped" {
        classify("mở âm nhạc") shouldBe Action.REJECT
        classify("đừng mở nhạc") shouldBe Action.REJECT
        classify("nhạc") shouldBe Action.REJECT
    }
})
