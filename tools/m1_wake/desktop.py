"""Stream exact staged Kotlin under JDK 17. No Docker, no Gradle process, no action dispatch."""
from worker_priority import configure
configure()

import argparse
import csv
import os
import re
import struct
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from screen import digest, recognizer, np
from stage_hybrid import patch, HERE, REPO, SOURCE
import sherpa_onnx

LOW = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
JVM = ["java", "-XX:ActiveProcessorCount=1", "-XX:+UseSerialGC", "-Xmx256m", "-Dfile.encoding=UTF-8"]


def compile_runner(work, consensus=False):
    cache = Path.home()/".gradle/caches/modules-2/files-2.1"
    jars = []
    for jar in ["kotlin-stdlib-2.2.21", "kotlin-compiler-embeddable-2.2.21", "kotlin-reflect-2.2.21",
                "kotlin-script-runtime-2.2.21", "kotlinx-coroutines-core-jvm-1.8.0", "annotations-13.0"]:
        artifact, version = jar.rsplit("-", 1)
        path, = cache.glob(f"*/{artifact}/{version}/*/{jar}.jar")
        jars.append(str(path))
    src = REPO/SOURCE
    stream = patch((src/"WakeStream.kt").read_text(encoding="utf8"))
    stream = re.sub(r"import (android|com[.]k2fsa)[.].*", "", stream)
    stream = stream.replace('File(file.parentFile, "temporal.f32")',
                            'File(file.parentFile.parentFile, "research-wake-v2/temporal.f32")')
    if consensus:
        stream = stream.replace("research-wake-v2/temporal.f32", "research-wake-v2/consensus.f32")
    (work/"WakeStream.kt").write_text(stream, encoding="utf8")
    probe = (src/"WakeProbe.kt").read_text(encoding="utf8").split("internal fun probeWake(")[0]
    (work/"WakeProbe.kt").write_text(re.sub(r"import com[.]k2fsa[.].*", "", probe), encoding="utf8")
    files = [work/"WakeProbe.kt", work/"WakeStream.kt", HERE/"HybridWake.kt", HERE/"Desktop.kt"]
    files.extend(src/(name+".kt") for name in ("Score", "WakePrefixModel", "WakeOnset", "WakeBandGate"))
    subprocess.run([*JVM, "-cp", os.pathsep.join(jars), "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler",
                    "-no-stdlib", "-no-reflect", "-classpath", jars[0], "-d", work, *files], check=True, creationflags=LOW)
    return [*JVM, "-cp", str(work)+os.pathsep+jars[0], "com.signapse.drive.lab.DesktopKt"]


def evaluate(cmd, root, block, rec):
    def fresh():
        config = sherpa_onnx.VadModelConfig()
        config.silero_vad.model = str(root/"silero.onnx")
        config.silero_vad.min_silence_duration = .45
        config.silero_vad.min_speech_duration = .15
        return sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=30)

    vad = fresh()
    with subprocess.Popen([*cmd, root, block], stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=LOW) as job:
        try:
            while True:
                kind, = struct.unpack(">i", job.stdout.read(4))
                if kind == 0:
                    report = dict(item.split("=") for item in job.stdout.read().decode().split())
                    if job.wait():
                        raise RuntimeError("JVM failed")
                    return report
                size, = struct.unpack(">i", job.stdout.read(4))
                if kind not in (1, 2, 3) or not 0 <= size <= 52000:
                    raise ValueError("Bad request")
                audio = np.frombuffer(job.stdout.read(size*4), "<f4")
                if kind == 1:
                    stream = rec.create_stream()
                    stream.accept_waveform(16000, audio)
                    rec.decode_stream(stream)
                    text = unicodedata.normalize("NFC", stream.result.text.lower())
                    words = re.findall(r"[^\W_]+", text)
                    reply = min(len(words), 4) if words[:3] == ["trợ", "lý", "ơi"] else 0
                elif kind == 2:
                    vad.accept_waveform(audio)
                    while not vad.empty():
                        vad.pop()
                    reply = int(vad.is_speech_detected())
                else:
                    vad = fresh()
                    reply = 0
                job.stdin.write(bytes([reply]))
                job.stdin.flush()
        finally:
            if job.poll() is None:
                job.kill()


def parity(cmd, root, row):
    import onnxruntime as ort
    import zipfile
    from temporal import spectrum, STEPS, STRIDE, SAMPLES
    model = root/"research-wake-v2/temporal.onnx"
    path = root/"stream/humandev.zip"
    if digest(model) != "d0a465b856097961156c1cd769351cc0c3fd323c30704a604feb9fa8333e68c0":
        raise ValueError("Unexpected ONNX")
    if digest(path) != row["inputSha"].lower():
        raise ValueError("Unexpected training audio")
    output = subprocess.check_output([*cmd, root, "parity"], creationflags=LOW)
    jvm = np.frombuffer(output, ">f8")
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    engine = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
    with zipfile.ZipFile(path) as archive:
        samples = np.frombuffer(archive.read("audio.pcm"), "<i2").astype("f")/32768
    chunks = []
    hop = STRIDE*320
    for i in range(0, len(jvm), 128):
        frames = spectrum(samples[i*hop:(i+127)*hop+SAMPLES])
        windows = np.lib.stride_tricks.sliding_window_view(frames, STEPS, axis=0)[::STRIDE]
        chunks.append(engine.run(None, {"mel": windows.swapaxes(1, 2)})[0][:, 0])
    expected = np.concatenate(chunks)
    if len(jvm) != 7984 or not np.array_equal(expected >= .97, jvm >= .97):
        raise ValueError("Changed proposal at .97")
    np.testing.assert_allclose(jvm, expected, atol=2e-5, rtol=0, equal_nan=False)
    print("humandev Kotlin vs ONNX", len(jvm), int((jvm >= .97).sum()), np.max(abs(jvm-expected)))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("--consensus", action="store_true")
    cli.add_argument("blocks", nargs="+")
    args = cli.parse_args()
    root = args.lab.resolve()
    if root.is_relative_to(REPO) or len(set(args.blocks)) != len(args.blocks):
        cli.error("External Lab and distinct block IDs required")
    for name, sha in [
        ("silero.onnx", "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f"),
        ("prefix/wake-prefix.f32", "f9bb01bc7a85f1a7bb888a854711abfd54ac3ace543115e77f320c59e151e878"),
    ]:
        if digest(root/name) != sha:
            raise ValueError("Asset mismatch")
    rows = {}
    for group in ["human", "humandev", "stress", "all", "loud", "loud2"]:
        with (REPO/f"emulator/M1-stream-r-{group}.csv").open(encoding="utf-8-sig") as f:
            rows.update({r["block"]: r for r in csv.DictReader(f)})
    with tempfile.TemporaryDirectory(dir=root/"research-wake-v2") as temp:
        cmd = compile_runner(Path(temp), args.consensus)
        if args.blocks == ["parity"]:
            return parity(cmd, root, rows["humandev"])
        rec = recognizer(root)
        print("block,rHits,hits,false,temporalAsr,temporalHits,inputSha", flush=True)
        failed = 0
        for block in args.blocks:
            row = rows[block]
            if digest(root/f"stream/{block}.zip") != row["inputSha"].lower():
                raise ValueError("Changed replay audio")
            report = evaluate(cmd, root, block, rec)
            hits = int(report.get("matchedSlots", report["hitSlots"]))
            if block == "self":
                hits -= int(report["playbackHits"])
            elif block in ("near", "stress", "bed") or block.startswith("negative"):
                hits = 0
            false = int(report["verified"])-hits
            failed += false
            print(block, row.get("matchedSlots", row["hitSlots"]), hits, false, report["temporalAsr"],
                  report["temporalHits"], row["inputSha"], sep=",", flush=True)
    if failed:
        raise SystemExit("False activation")


if __name__ == "__main__":
    main()
