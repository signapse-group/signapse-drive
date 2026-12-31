"""Make the isolated Lab ONSET route load file-backed weights. No change to R4."""
from pathlib import Path
import argparse
import hashlib
from stage_hybrid import REPO,SOURCE

PIN="a6c4b82b4ce2367ad47d3a3988089cbef7a3e6c7e45d8fd53c03a9b690e98259"
LAYOUT="85f40fae38e08e77f8269eb1b5908bc87e8efbcd974e45674cd00d8fe7534a5b"
EXTERNAL={"wake.onnx":"32340b947d91da133b45e25863b0ef89d2f6cc9ed41950fb458ab70fae91cfef",
          "wake.bin":"66ae3068c8d074e4b7fbea1c4fc0f6ad3498ec136d7a8773688afaf91a4cff29"}


def change(path, edits):
    if path.resolve()!=path or path.stat().st_nlink!=1:
        raise ValueError("Need an independent snapshot")
    body=path.read_text(encoding="utf8")
    for old,new in edits:
        if body.count(old)!=1:
            raise ValueError(f"Source changed: {path.name} {old}")
        body=body.replace(old,new)
    path.write_text(body,encoding="utf8")


def background(root):
    import shutil
    manifest=root/"app/src/main/AndroidManifest.xml"
    change(manifest,[('</manifest>', '''    <instrumentation android:name="com.signapse.drive.lab.StreamProbe"
        android:targetPackage="${applicationId}" />
</manifest>''')])
    shutil.copyfile(Path(__file__).with_name("StreamProbe.kt"),root/SOURCE/"StreamProbe.kt")
    change(root/SOURCE/"WakeStream.kt", [('softwareUi=1 mapped=', 'softwareUi=1 backgroundProbe=1 mapped=')])
    change(root/"tools/emulator-test.ps1", [('            Start-DriveActivity\n            # Keep one', '''            if ($StreamSet -and $OnsetCheck) {
                $run = Invoke-DriveAdb shell am instrument -w "$pkg/com.signapse.drive.lab.StreamProbe"
                if ($run -notcontains 'INSTRUMENTATION_CODE: -1') {
                    throw "Background probe failed: $($run -join ' ')"
                }
                $report = Invoke-DriveAdb shell run-as $pkg cat files/report
                if (!$report) { throw 'Missing instrumentation report' }
                return $report
            }
            Start-DriveActivity
            # Keep one''')])


def page_window(root):
    import shutil
    shutil.copyfile(Path(__file__).with_name("WeightWindow.kt"),root/SOURCE/"WeightWindow.kt")
    change(root/SOURCE/"WakeStream.kt",[
        ("val standby = Debug.getPss()", """val window = WeightWindow()
    val standby = Debug.getPss()
    fun decodeWindow(rec: OfflineRecognizer, samples: FloatArray) =
        window.usePages { transcribe(rec, samples) }"""),
        ("recognizer = fresh", "recognizer = fresh\n                    window.attach()"),
        ("                recognizer?.release()","                window.detach()\n                recognizer?.release()"),
        ("    } finally {\n        recognizer?.release()", "    } finally {\n        window.detach()\n        recognizer?.release()"),
        ("val first = transcribe(asr,", "val first = decodeWindow(asr,"),
        ("val second = transcribe(asr,", "val second = decodeWindow(asr,"),
        ("val check = transcribe(asr,", "val check = decodeWindow(asr,"),
        ("mapped=1 candidates=", "mapped=1 binds=${window.binds} reclaims=${window.passes} reclaimGapMs=${window.peakGapMs} candidates=")])


def stage(root,mapped,external=False,pin=PIN):
    if root.is_relative_to(REPO) or root.name!="snapshot":
        raise ValueError("Use an external snapshot")
    # A background listener does not need an accelerated rendering surface.
    change(root/"app/src/main/AndroidManifest.xml",[
        ('<application android:allowBackup','<application android:hardwareAccelerated="false" android:allowBackup')])
    change(root/SOURCE/"WakeStream.kt", [
        ('"streamSeconds=${ticks/100} candidates=', '"streamSeconds=${ticks/100} softwareUi=1 mapped='+str(int(mapped))+' candidates=')])
    if external:
        for name,digest in EXTERNAL.items():
            with (root/"weights"/name).open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
                    raise ValueError("Unexpected external data")
        change(root/SOURCE/"Benchmark.kt", [
            ('"vi-opt" -> "extended.onnx"', '"vi-opt" -> if (profile == Profile.ONSET) "wake.onnx" else "extended.onnx"'),
            ('val files = names.toMutableList()', '''val files = names.toMutableList()
        if ("wake.onnx" in files) files.add("wake.bin")'''),
            ('"extended.onnx" -> require(hex', ''.join(f'"{k}" -> require(hex == "{v}")\n                ' for k,v in EXTERNAL.items())+'"extended.onnx" -> require(hex'),
            ('directory: File, noArena: Boolean, create:', 'directory: File, noArena: Boolean, externalWeights: Boolean = false, create:'),
            ('file.writeText("EnableCpuMemArena=0\\n", Charsets.US_ASCII)', '''val flags = if (externalWeights) "GraphOptimizationLevel=0\\nSessionConfig.session.disable_prepacking=1\\n" else ""
        file.writeText("EnableCpuMemArena=0\\n$flags", Charsets.US_ASCII)'''),
            ('fun loadOffline() = withCpuProvider(dir, noArena)', 'fun loadOffline() = withCpuProvider(dir, noArena, encoder == "wake.onnx")')])
        change(root/"tools/emulator-test.ps1",[
            ('Get-Item -LiteralPath "$Lab/extended.onnx"', '''if ($OnsetCheck) { Get-Item -LiteralPath "$repo/weights/wake.onnx","$repo/weights/wake.bin" }
            else { Get-Item -LiteralPath "$Lab/extended.onnx" }'''),
            ("if ($Ort) { $inputs += ' r4.ort' }","if ($OnsetCheck -and !$Cabin) { $inputs += ' wake.bin' }\n        if ($Ort) { $inputs += ' r4.ort' }")])
        change(root/SOURCE/"WakeStream.kt",[
            ('mapped=0 candidates=', 'mapped=0 externalWeights=1 candidates='),
            ('val standby = Debug.getPss()', '''val standby = Debug.getPss()
    val initialNative = Debug.getNativeHeapAllocatedSize()/1024
    var loadedNative = 0L
    var loadedPss = 0L'''),
            ('val loaded = LoadSample()', '''val loaded = LoadSample()
                    loadedNative = maxOf(loadedNative,Debug.getNativeHeapAllocatedSize()/1024)
                    loadedPss = maxOf(loadedPss,Debug.getPss())'''),
            ('"standbyKiB=$standby ', '"initialNative=$initialNative loadedNative=$loadedNative loadedPss=$loadedPss standbyKiB=$standby ')])
        return
    if not mapped:
        return
    with (root/"weights/wake.ort").open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=pin:
            raise ValueError("Unexpected VI export")
    change(root/SOURCE/"Benchmark.kt", [
        ('"vi-opt" -> "extended.onnx"', '"vi-opt" -> if (profile == Profile.ONSET) "wake.ort" else "extended.onnx"'),
        ('"extended.onnx" -> require(hex', '"wake.ort" -> require(hex == "'+pin+'")\n                "extended.onnx" -> require(hex'),
        ('directory: File, noArena: Boolean, create:', 'directory: File, noArena: Boolean, mapped: Boolean = false, create:'),
        ('file.writeText("EnableCpuMemArena=0\\n", Charsets.US_ASCII)', '''val flags = if (mapped) """
            GraphOptimizationLevel=0
            SessionConfig.session.use_memory_mapped_ort_model=1
            SessionConfig.session.use_ort_model_bytes_for_initializers=1
            SessionConfig.session.disable_prepacking=1
        """.trimIndent() else ""
        file.writeText("EnableCpuMemArena=0\\n$flags", Charsets.US_ASCII)'''),
        ('fun loadOffline() = withCpuProvider(dir, noArena)', 'fun loadOffline() = withCpuProvider(dir, noArena, encoder == "wake.ort")')])
    change(root/"tools/emulator-test.ps1",[
        ('Get-Item -LiteralPath "$Lab/extended.onnx"', '''if ($OnsetCheck) { Get-Item -LiteralPath "$repo/weights/wake.ort" }
            else { Get-Item -LiteralPath "$Lab/extended.onnx" }'''),
        ("if ($Ort) { $inputs += ' r4.ort' }","if ($OnsetCheck -and !$Cabin) { $inputs += ' wake.ort' }\n        if ($Ort) { $inputs += ' r4.ort' }")])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("snapshot",type=Path)
    cli.add_argument("mode",choices=("software","mapped","background","control","external","pages","layout"))
    args=cli.parse_args()
    stage(args.snapshot.resolve(),args.mode in ("mapped","background","pages","layout"),args.mode=="external",LAYOUT if args.mode=="layout" else PIN)
    if args.mode in ("background","control","external","pages","layout"):
        background(args.snapshot.resolve())
    if args.mode in ("pages","layout"):
        page_window(args.snapshot.resolve())
