package com.signapse.drive.lab

import com.signapse.drive.intent.Candidate
import com.signapse.drive.intent.Evidence
import com.signapse.drive.intent.IntentBridge
import com.signapse.drive.intent.IntentV3
import com.signapse.drive.intent.Policy
import com.signapse.drive.intent.Slots
import com.signapse.drive.intent.tokenize
import io.kotest.core.spec.style.StringSpec
import io.kotest.matchers.shouldBe
import java.io.File

class LearnedIntentTest : StringSpec({
    val corpus = File(requireNotNull(System.getProperty("drive.corpus")))
    val model = IntentBridge(corpus.resolve("models"))

    "no wording can override model disagreement or a weak margin" {
        val words = tokenize("mở nhạc")
        val play = Candidate("PLAY_MUSIC", .99)
        val other = Candidate("NAVIGATE", .99)
        IntentV3.combine(words, play, other, .25).second.label shouldBe null
        val disputed = IntentV3.combine(tokenize("dẫn đường đến bắc giang"),
            Candidate("STOP_NAVIGATION", .23), Candidate("NAVIGATE", .11), .25).second
        disputed.reason shouldBe "disagreement"
        disputed.label shouldBe null
        Policy.decide(words, play.copy(gap = .1), .4).label shouldBe null
        Policy.decide(words, play.copy(gap = Double.NaN), .4).label shouldBe null
    }

    "unseen destinations are copied from the spoken span only" {
        for (name in listOf("bắc giang", "quy nhơn", "phú yên")) {
            val text = "chỉ đường đến $name"
            val alternate = "dẫn đường đến $name"
            Slots.infer("NAVIGATE", tokenize(alternate)).parameter shouldBe name
            val decision = model.evaluate(text)
            decision.label shouldBe "NAVIGATE"
            decision.parameter shouldBe name
            Evidence.supports(text, decision) shouldBe true
            Evidence.supports(text, decision.copy(parameter = "huế")) shouldBe false
        }
    }

    "polite framing is not a closed list of music commands" {
        for (text in listOf("mở nhạc", "mở nhạc đi", "mở nhạc nhé", "giúp tôi mở nhạc", "mở nhạc cho anh", "cho anh nghe nhạc")) {
            val decision = model.evaluate(text)
            decision.label shouldBe "PLAY_MUSIC"
            decision.parameter shouldBe null
            Evidence.supports(text, decision) shouldBe true
        }
    }

    "a slot cannot swallow a second request, a negation or a question" {
        for (text in listOf(
            "đừng dẫn đường đến bắc giang", "dẫn đường đến quy nhơn rồi mở nhạc",
            "dẫn đường đến bắc giang và bật nhạc", "dẫn đường đến bắc giang được không?",
            "mở nhạc rồi tắt nhạc", "dẫn đường đến", "cho tiếng nhỏ hơn"
        )) {
            val result = model.evaluate(text)
            Evidence.supports(text, result) shouldBe false
        }
    }

    "the sequence model preserves an unseen search category" {
        Slots.infer("SEARCH_PLACE", tokenize("tìm tiệm bánh gần đây")).parameter shouldBe "tiệm bánh"
    }

    "numeric normalization does not infer an action" {
        Slots.infer("SET_VOLUME", tokenize("đặt âm lượng bốn mươi lăm")).parameter shouldBe "45"
        Slots.infer("SET_VOLUME", tokenize("đặt âm lượng 101")).label shouldBe null
        Slots.infer("SEEK", tokenize("tua lùi 18 giây")).parameter shouldBe "-18s"
    }

    "replay the existing text corpus through real weights without using expected labels at inference" {
        val rows = corpus.resolve("cases.csv").readLines()
        rows.size shouldBe 845
        val errors = mutableListOf<Int>()
        var correct = 0
        var negatives = 0
        var held = 0
        var supported = 0
        var candidates = 0
        var wrongLabels = 0
        var wrongSlots = 0
        val unsafe = mutableListOf<Int>()
        for ((index, line) in rows.withIndex()) {
            val fields = line.split(',')
            val text = fields[2]
            val result = model.evaluate(text)
            val label = fields[1]
            val negative = label in Policy.safe || label == "BLOCK"
            if (negative) negatives++
            if (Evidence.supportsLabel(label)) supported++
            if (result.label != null) {
                if (negative) unsafe.add(index + 1)
                if (result.label == label) {
                    candidates++
                    if (fields[3] != "-" && fields[3] != result.parameter) wrongSlots++
                } else if (!negative) wrongLabels++
            }
            if (!Evidence.supports(text, result)) {
                if (!negative) held++
            } else if (negative || result.label != label ||
                (fields[3] != "-" && result.parameter != fields[3])) {
                println("Row ${index+1} expected $label, got $result")
                errors.add(index + 1)
            } else correct++
        }
        println("Correct $correct, held $held, negatives $negatives, errors $errors")
        println("Supported $supported, matching candidates $candidates, unsafe before evidence $unsafe")
        println("Before evidence, wrong labels $wrongLabels, incorrect annotated parameters $wrongSlots")
        negatives shouldBe 294
        (supported >= 209) shouldBe true
        wrongLabels shouldBe 0
        wrongSlots shouldBe 0
        (candidates >= 185) shouldBe true
        unsafe shouldBe emptyList<Int>()
        errors shouldBe emptyList<Int>()
        (correct >= 67) shouldBe true
    }
})
