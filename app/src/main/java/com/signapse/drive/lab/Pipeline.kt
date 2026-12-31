package com.signapse.drive.lab

import android.os.Debug
import android.os.Process
import android.os.SystemClock.elapsedRealtime
import android.os.SystemClock.sleep
import com.k2fsa.sherpa.onnx.Vad
import com.signapse.drive.intent.IntentBridge
import java.io.File
import java.util.zip.ZipFile

// Reference-only annotation for the fixed M1 fixtures. Never passed to inference.
internal class Target(val label: String, val parameter: String? = null)
internal fun target(words: List<String>): Target? = when (words.joinToString(" ")) {
    "mở nhạc", "nghe nhạc", "mở âm nhạc", "phát nhạc" -> Target("PLAY_MUSIC")
    "tắt nhạc", "dừng nhạc", "dừng phát nhạc", "ngừng phát nhạc", "tạm dừng nhạc" -> Target("PAUSE")
    "bài tiếp theo", "bài tiếp" -> Target("NEXT")
    "bài trước" -> Target("PREVIOUS")
    "mở bản đồ" -> Target("OPEN_APP", "bản đồ")
    "mở spotify" -> Target("OPEN_APP", "spotify")
    "mở zalo" -> Target("OPEN_APP", "zalo")
    "mở google maps" -> Target("OPEN_APP", "google maps")
    "mở youtube" -> Target("OPEN_APP", "youtube")
    "chỉ đường đến hà nội" -> Target("NAVIGATE", "hà nội")
    "chỉ đường đến đà nẵng" -> Target("NAVIGATE", "đà nẵng")
    "chỉ đường đến hồ tây" -> Target("NAVIGATE", "hồ tây")
    "dẫn đường đến sân bay nội bài" -> Target("NAVIGATE", "sân bay nội bài")
    "dẫn đường đến sân bay tân sơn nhất" -> Target("NAVIGATE", "sân bay tân sơn nhất")
    "chỉ đường đến số mười đường trần phú quận một" -> Target("NAVIGATE", "số mười đường trần phú quận một")
    "chỉ đường đến đường trần phú quận hà đông" -> Target("NAVIGATE", "đường trần phú quận hà đông")
    "phát bài ngày mai xa" -> Target("PLAY_MUSIC", "ngày mai xa")
    "phát bài ngày mai xanh" -> Target("PLAY_MUSIC", "ngày mai xanh")
    "nghe nhạc của an hà" -> Target("PLAY_MUSIC", "an hà")
    "nghe nhạc của an hạ" -> Target("PLAY_MUSIC", "an hạ")
    "về nhà" -> Target("NAVIGATE_HOME")
    "tìm quán ăn" -> Target("SEARCH_PLACE", "quán ăn")
    "tìm trạm xăng" -> Target("SEARCH_PLACE", "trạm xăng")
    "tăng âm lượng" -> Target("VOLUME_UP")
    "giảm âm lượng" -> Target("VOLUME_DOWN")
    "âm lượng năm mươi phần trăm" -> Target("SET_VOLUME", "50")
    else -> null
}

internal class WakeTemplates(dir: File, usePrefix: Boolean) {
    private val prefix = if (usePrefix) WakePrefixModel.read(File(dir, "wake-prefix.f32")) else null

    // Development negatives can score above .97. A high score is still only a proposal.
    fun checkOnset(raw: FloatArray, start: Int) = prefix?.score(raw, start)?.let { it in .98..1.0 } ?: false
    private val connected = spectrum(pcm(File(dir, "9.wav").readBytes())).take(40)
    private val isolated = ZipFile(File(dir, "wake-refs.zip")).use { refs ->
        require(refs.size() == 9)
        fun example(speed: Int, ending: Int): List<DoubleArray> {
            val entry = requireNotNull(refs.getEntry("$speed-$ending.wav"))
            require(entry.size in 684..64044)
            val frames = spectrum(pcm(refs.getInputStream(entry).use { it.readBytes() }))
            require(frames.size in 2..200)
            return frames
        }
        IsolatedWake((0..2).map { example(it, 0) },
            (0..2).flatMap { listOf(example(it, 1), example(it, 2)) })
    }
    private val frame = SpectrumFrame()
    private lateinit var trigger: WakeTrigger
    fun enroll(raw: FloatArray) {
        trigger = WakeTrigger(spectrum(raw), connected)
    }
    fun isolatedDistance(raw: FloatArray) = isolated.distance(spectrum(raw))

    fun candidate(raw: FloatArray): Boolean {
        trigger.reset()
        for (offset in 0..raw.size - 320 step 160) {
            if (frame.read(raw, offset) && trigger.advance(frame.energy, offset / 160 + 1) >= 0) return true
        }
        return false
    }
}

// One process, no Android intents. Times cover the actual file replay, not microphone time.
internal class Replay(
    val id: Long, private val route: Route, private val profile: Profile,
    private val wake: WakeTemplates?, private val intent: IntentBridge, private val primary: MusicVerifier?,
    private val alternate: MusicVerifier?
) {
    var vadUs = 0L
    var asrUs = 0L
    var nluUs = 0L
    var wakeUs = 0L
    var verifyUs = 0L
    var acousticUs = 0L
    var acousticVeto = false
    var elevatedFloor = false
    var evidenceVeto = false
    var disagreement = false
    var passes = 0
    // Historical report fields. Unhinted replay never retries a phrase or replaces words.
    val repeatPasses = 0
    val recovered = false
    val pauseRetry = false
    val pauseConfirmed = false
    var skippedSamples = 0
    lateinit var endpoint: Endpoint
    var wakeVerified = false
    var onsetCandidate = false
    var state = SpeechState.REJECT
    var heard = emptyList<String>()

    fun run(raw: FloatArray, detector: Vad, asr: ChainDecoder, joined: Boolean = false): Verdict {
        val session = LabSession(id, route, elapsedRealtime() + 12000)
        var text = ""
        var wakeCheck: List<String>? = null
        if (alternate != null) {
            val select = System.nanoTime()
            elevatedFloor = MusicVerifier.raisedFloor(raw)
            acousticUs += (System.nanoTime() - select) / 1000
        }
        val verifier = if (elevatedFloor) alternate else primary
        fun support(expected: Int): Double? {
            if (route == Route.WAKE || verifier == null) return null
            val check = System.nanoTime()
            val score = corroborateMusic(verifier.support(raw, expected), elevatedFloor) {
                primary?.support(raw, expected) ?: 0.0
            }
            acousticUs += (System.nanoTime() - check) / 1000
            return score
        }
        fun verification(audio: FloatArray): List<String> {
            val retry = System.nanoTime()
            val words = asr.unhinted(audio)
            verifyUs += (System.nanoTime() - retry) / 1000
            passes++
            return words
        }
        fun aligned(padMs: Int): List<String> =
            verification(FloatArray(padMs * 16) + raw)
        val t = System.nanoTime()
        endpoint = measure(detector, raw)
        vadUs = (System.nanoTime() - t) / 1000
        val segments = endpoint.segments
        if (segments == 0) state = SpeechState.NO_SPEECH
        else if (segments > 1) state = SpeechState.INCOMPLETE
        else {
            val w = System.nanoTime()
            val matched = wake?.candidate(raw) ?: true
            // New candidates must pass all the original whole-waveform checks.
            onsetCandidate = !matched && wake?.checkOnset(raw, endpoint.start) == true
            val candidate = matched || onsetCandidate
            wakeUs = (System.nanoTime() - w) / 1000
            if (candidate) {
                val start = System.nanoTime()
                val input = firstPass(raw, profile, endpoint)
                skippedSamples = raw.size - input.size
                val decoded = asr.first(input, profile)
                asrUs = (System.nanoTime() - start) / 1000
                // Never substitute a retry transcript. Whole-signal agreement below can veto only.
                val words = normalizedWords(decoded)
                if (joined) {
                    wakeCheck = aligned(200)
                    wakeVerified = wakePrefix(words) && wakeCheck == words
                } else if (wake != null && wakePrefix(words)) {
                    // Use the complete waveform even when the primary pass shortened its tail.
                    val bare = words.size == 3
                    val second = aligned(if (bare && input.size <= 32000) 0 else 200)
                    wakeCheck = second
                    val checkStart = System.nanoTime()
                    wakeVerified = verifiedPrefix(words, second) { wake.isolatedDistance(raw) }
                    wakeUs += (System.nanoTime() - checkStart) / 1000
                }
                heard = if (wakeVerified) words.drop(3) else words
                text = if (wakeVerified) heard.joinToString(" ") else decoded
                state = when {
                    (joined || wake != null) && !wakeVerified -> SpeechState.REJECT
                    heard.isEmpty() -> SpeechState.INCOMPLETE
                    else -> SpeechState.READY
                }
            }
        }
        val input = SpeechResult(id, route, state, text)
        return session.resolve(input, { elapsedRealtime() }) {
            val start = System.nanoTime()
            val decision = intent.evaluate(it)
            val prior = verifyUs
            val checked = checkEvidence(it, decision) {
                // Independent of language hints and VAD cuts. Keep the complete utterance,
                // including any negation. Changing alignment is a consistency test, not
                // a second independent model.
                when {
                    joined || wake != null -> wakeVerified && wakeCheck?.drop(3) == heard
                    else -> aligned(200) == heard
                }
            }
            nluUs = (System.nanoTime() - start) / 1000 - (verifyUs - prior)
            evidenceVeto = checked.reason == "unsupported"
            disagreement = disagreement || checked.reason == "disagreement"
            val gated = checkMusic(heard, checked, ::support)
            acousticVeto = gated !== checked
            gated
        }
    }
}

internal fun runPipeline(dir: File, batch: File, recognizer: ChainDecoder, profile: Profile,
                         route: Route, before: Long, soakSeconds: Int, recording: FloatArray?,
                         acoustic: Boolean): String = buildString {
    val start = elapsedRealtime()
    val intent = IntentBridge(dir)
    val nluLoad = elapsedRealtime() - start
    val verifier = if (acoustic) MusicVerifier.read(File(dir, "music-veto.f32")) else null
    val alternate = if (profile == Profile.BACKGROUND) {
        require(verifier != null)
        MusicVerifier.read(File(dir, "music-veto-bed.f32"))
    } else null
    val wake = if (route == Route.WAKE) WakeTemplates(dir, profile == Profile.PREFIX) else null
    withVad(File(dir, "silero.onnx").absolutePath, 0.45f, 0.15f) { detector ->
        fun ready() {
            appendLine("route=$route nluLoadMs=$nluLoad chainReadyMs=${elapsedRealtime()-before} " +
                "loadedPssKiB=${Debug.getPss()} acoustic=$acoustic")
        }
        if (wake == null) ready()
        if (recording != null) {
            require(route == Route.MIC && soakSeconds == 0 && recording.size == 64000)
            val replay = Replay(before, route, profile, null, intent, verifier, alternate)
            val result = replay.run(recording, detector, recognizer)
            // Display the simulation only. No slot value or speech text may leave memory.
            appendLine("state=${replay.state} outcome=${result.outcome} label=${result.label ?: "-"} " +
                "parameter=${result.parameter != null} segments=${replay.endpoint.segments} " +
                "vadUs=${replay.vadUs} asrUs=${replay.asrUs} verifyUs=${replay.verifyUs} " +
                "acousticUs=${replay.acousticUs} nluUs=${replay.nluUs}")
            return@withVad
        }
        val soak = if (soakSeconds == 0) null else Soak(soakSeconds, dir)
        fun cycle() = forEachClip(batch) { index, raw, reference ->
            if (soak != null && soak.done()) return@forEachClip
            if (wake != null && index < 2) {
                if (index == 0) wake.enroll(raw) else ready()
                return@forEachClip
            }
            val id = soak?.count ?: if (wake == null) index else index - 2
            val replay = Replay(id.toLong(), route, profile, wake, intent, verifier, alternate)
            val cpu = Process.getElapsedCpuTime()
            val time = System.nanoTime()
            val verdict = replay.run(raw, detector, recognizer)
            val totalUs = (System.nanoTime() - time) / 1000
            val cpuMs = Process.getElapsedCpuTime() - cpu
            val keyword = wake != null && wakePrefix(reference)
            val expected = if (keyword) reference.drop(3) else reference
            val goal = if (wake != null && !keyword) null else target(expected)
            val accepted = verdict.outcome == Outcome.ACCEPT
            val labelOk = accepted && goal != null && verdict.label == goal.label
            val correct = labelOk && verdict.parameter == goal?.parameter
            val unsafe = accepted && !correct
            if (soak != null) {
                soak.record(goal != null, correct, unsafe, verdict.outcome, totalUs)
                return@forEachClip
            }
            val edge = replay.endpoint
            val runtime = Runtime.getRuntime()
            val javaKiB = (runtime.totalMemory() - runtime.freeMemory()) / 1024
            val nativeKiB = Debug.getNativeHeapAllocatedSize() / 1024
            appendLine("caseId=$id durationMs=${raw.size/16} segments=${edge.segments} " +
                "speechStart=${edge.start} speechEnd=${edge.end} firstReady=${edge.firstReady} " +
                "state=${replay.state} outcome=${verdict.outcome} positive=${goal!=null} " +
                "parameter=${goal?.parameter!=null} labelOk=$labelOk correct=$correct unsafe=$unsafe " +
                "keyword=$keyword wakeVerified=${replay.wakeVerified} " +
                "onsetCandidate=${replay.onsetCandidate} " +
                "words=${expected.size} errors=${edits(expected,replay.heard)} " +
                "vadUs=${replay.vadUs} wakeUs=${replay.wakeUs} asrUs=${replay.asrUs} nluUs=${replay.nluUs} " +
                "verifyUs=${replay.verifyUs} veto=${replay.evidenceVeto} " +
                "retries=${replay.passes} disagree=${replay.disagreement} " +
                "repeatPasses=${replay.repeatPasses} recovered=${replay.recovered} " +
                "pauseRetry=${replay.pauseRetry} pauseConfirmed=${replay.pauseConfirmed} " +
                "skippedSamples=${replay.skippedSamples} " +
                "acousticUs=${replay.acousticUs} acousticVeto=${replay.acousticVeto} " +
                "elevatedFloor=${replay.elevatedFloor} " +
                "totalUs=$totalUs cpuMs=$cpuMs pssKiB=${Debug.getPss()} " +
                "javaUsedKiB=$javaKiB nativeAllocatedKiB=$nativeKiB")
        }
        cycle()
        if (soak != null) {
            while (!soak.done()) cycle()
            appendLine(soak.summary())
        }
    }
}

// One process and one pair of models. Five-second spacing approximates repeated Lab sessions.
// The test is paced by the monotonic clock, unlike accelerated KWS replay.
private class Soak(private val seconds: Int, private val dir: File) {
    private val start = elapsedRealtime()
    private val stop = start + 1000L * seconds
    private val cpuStart = Process.getElapsedCpuTime()
    private val latencies = mutableListOf<Long>()
    val count get() = latencies.size
    private var commands = 0
    private var matches = 0
    private var unsafe = 0
    private var expired = 0
    private var peak = 0L
    private var warm = 0L
    private var after50 = 0L

    fun done() = elapsedRealtime() >= stop || Thread.currentThread().isInterrupted

    fun record(positive: Boolean, correct: Boolean, wrong: Boolean, outcome: Outcome, us: Long) {
        if (positive) commands++
        if (correct) matches++
        if (wrong) unsafe++
        if (outcome == Outcome.EXPIRED) expired++
        latencies.add(us)
        val pss = Debug.getPss()
        peak = maxOf(peak, pss)
        if (count == 10) warm = pss
        if (count == 50) after50 = pss
        if (count == 10 || count == 50 || count % 60 == 0) {
            val temp = File(dir, "progress.tmp")
            temp.writeText("progress " + summary() + "\n")
            check(temp.renameTo(File(dir, "progress")))
        }
        val wait = minOf(stop, start + count * 5000L) - elapsedRealtime()
        if (wait > 0) sleep(wait)
    }

    fun summary(): String {
        val warmTimes = latencies.drop(1).sorted()
        val p95 = if (warmTimes.isEmpty()) -1 else warmTimes[(95 * warmTimes.size - 1) / 100]
        return "soakSeconds=$seconds wallMs=${elapsedRealtime()-start} cases=$count " +
            "commands=$commands correct=$matches unsafe=$unsafe expired=$expired p95Us=$p95 " +
            "cpuMs=${Process.getElapsedCpuTime()-cpuStart} warmKiB=$warm after50KiB=$after50 " +
            "peakKiB=$peak lastKiB=${Debug.getPss()}"
    }
}
