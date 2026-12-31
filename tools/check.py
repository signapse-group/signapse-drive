"""CI checks for tracked files, documentation and the actual debug build."""
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
for name in filter(None, files):
    p = Path(name)
    if p.suffix.lower() in {".apk", ".aar", ".aab", ".wav", ".pcm", ".onnx",
                            ".keystore", ".jks", ".pem", ".log", ".mp3", ".m4a",
                            ".ref", ".tsv", ".zip", ".gz", ".flac", ".parquet", ".ort"} or (
            p.match("music-veto*.f32") or p.match("wake-prefix*.f32")):
        sys.exit(f"Unexpected binary or private data file: {p}")
    if p.suffix != ".md":
        continue
    text = p.read_text(encoding="utf8")
    if any(line.rstrip() != line for line in text.splitlines()):
        sys.exit(f"Trailing whitespace in {p}")
    for link, anchor in re.findall(r"\]\(([^)#]+\.md)(?:#([^)]+))?\)", text):
        if "://" in link:
            continue
        doc = (p.parent / link).read_text(encoding="utf8")
        headings = re.findall(r"^#+ (.*)$", doc, re.M)
        if anchor and anchor not in [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings]:
            sys.exit(f"Broken link in {p}: {link}#{anchor}")

def check_apk(variant, abi):
    with zipfile.ZipFile(f"app/build/outputs/apk/{variant}/app-{variant}.apk") as apk:
        libs = [f for f in apk.namelist() if f.endswith(".so")]
        if {f.split("/")[1] for f in libs} != {abi}:
            sys.exit(f"Unexpected ABI in {variant}")
        for name in ("drive-slots.weights", "music-verifier.classes"):
            if apk.read(name) != (Path("intent/bridge/resources") / name).read_bytes():
                sys.exit(f"Missing or mismatched inference resource in {variant}: {name}")
        for lib in ("libsherpa-onnx-jni.so", "libonnxruntime.so"):
            if f"lib/{abi}/{lib}" not in libs:
                sys.exit(f"Missing native library in {variant}")
        if any(f.endswith((".onnx", ".ort", ".wav", ".pcm", ".f32", "/ft.json", "/svm.json")) for f in apk.namelist()):
            sys.exit("Unexpected model or audio in APK")


if "--emulator" in sys.argv:
    check_apk("emulator", "x86_64")
if "--build" in sys.argv:
    build = Path("app/build")
    suites = [ET.parse(f).getroot() for f in (build/"test-results/testDebugUnitTest").glob("TEST-*.xml")]
    for name, minimum in {"LearnedIntentTest": 7, "ScoreTest": 5, "WakeTest": 15, "EvaluationTest": 16,
                          "SessionTest": 8, "MicGuardTest": 3, "VoiceCacheTest": 6, "MusicVerifierTest": 5, "WakePrefixTest": 2, "TriggerGateTest": 6}.items():
        matching = [s for s in suites if s.get("name") == "com.signapse.drive.lab."+name]
        if any(int(s.get("errors")) or int(s.get("failures")) for s in matching):
            sys.exit(f"Failing unit tests in {name}")
        count = sum(int(s.get("tests"))-int(s.get("skipped")) for s in matching)
        if count < minimum:
            sys.exit(f"Missing unit tests in {name}")
    manifest = ET.parse(build/"intermediates/merged_manifests/debug/processDebugManifest/AndroidManifest.xml")
    permissions = {node.get("{http://schemas.android.com/apk/res/android}name")
                   for node in manifest.getroot() if node.tag.startswith("uses-permission")}
    if permissions != {"android.permission.RECORD_AUDIO", "android.permission.SYSTEM_ALERT_WINDOW",
                       "android.permission.FOREGROUND_SERVICE", "android.permission.FOREGROUND_SERVICE_MICROPHONE",
                       "android.permission.POST_NOTIFICATIONS"}:
        sys.exit("Unexpected permissions")
    check_apk("debug", "arm64-v8a")
print("Checks passed")
