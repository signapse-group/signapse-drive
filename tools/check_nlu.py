"""Detect new literal language rules in Android and Intent VI source."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "tools/nlu_legacy.txt"
TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|""".*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)
MATCH = re.compile(
    r'(?:[!=]==?|\b(?:Regex|Pattern\.compile|matches|matchEntire|equals|contains|'
    r'startsWith|endsWith|replace|setOf|listOf|mapOf|arrayOf|mutableSetOf|'
    r'mutableListOf|mutableMapOf|Set\.of|List\.of|Map\.of)\s*\()\s*$'
)
AFTER = re.compile(r'\s*(?:->|==|!=|\.toRegex\(|\bto\s+)')
# Existing presentation classes also contain inline messages. Still check comparisons.
PRESENTATION = {"DriveActivity.kt", "DrivePanel.kt", "DriveVoice.kt", "WakeService.kt",
                "MapsActions.kt", "MediaActions.kt", "TrialActivity.kt"}


def sources(root):
    for folder in (root / "intent", root / "app/src"):
        for path in folder.rglob("*"):
            if path.suffix not in {".kt", ".java"}:
                continue
            parts = path.relative_to(folder).parts
            if parts[0].lower().startswith(("test", "androidtest")) or "build" in parts:
                continue
            if folder.name == "src" and parts[0] in {"emulator", "trialEmulator"}:
                continue
            if path.relative_to(root).as_posix() in {"intent/v2/Bench.kt", "intent/v3/Bench.kt", "intent/cascade/Measure.kt"}:
                continue
            yield path


def findings(path, source):
    # Preserve line numbers while ignoring comments and treating raw strings as one token.
    def clean(match):
        token = match[0]
        return "\n" * token.count("\n") if token.startswith("/") else token

    code = TOKEN.sub(clean, source)
    lines = code.split("\n")
    seen = set()
    for match in TOKEN.finditer(code):
        token = match[0]
        if not token.startswith('"'):
            continue
        value = token[3:-3] if token.startswith('"""') else token[1:-1]
        value = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m[1], 16)), value)
        value = unicodedata.normalize("NFC", value)
        if not any(c.isalpha() for c in value):
            continue
        if re.fullmatch(r"[A-Z][A-Z_0-9]*|S_[a-z]+", value):
            continue  # Structured action IDs.
        index = code.count("\n", 0, match.start())
        if index in seen:
            continue
        before = code[max(0, match.start() - 120):match.start()]
        after = code[match.end():match.end() + 40]
        context = MATCH.search(before) or AFTER.match(after)
        # Technical identifiers and numeric normalization are not command vocabularies.
        # These checks apply to individual tokens, never to the rest of a line.
        if path.parts[0] == "intent":
            if re.fullmatch("[a-z_]+", value) and re.search(
                r'(?:\.reason\s*[!=]=|\bblock\(|\bDecision\([^()]*,|\bstrings\(|'
                r'\bconfig\.(?:getInt|optDouble)\()\s*$', before
            ):
                continue
            if value == r"[^\\p{L}\\p{N}\\p{M}]+":
                continue
            if path.as_posix() == "intent/v2/IntentVi.kt":
                numeric = {"không một hai ba bốn năm sáu bảy tám chín", "lăm", "mốt", "tư",
                           "một", "nửa", "trăm", "mười", "mươi"}
                if value in numeric and code.rfind("private object Numbers {", 0, match.start()) > code.rfind("\n}", 0, match.start()):
                    continue
        if not context and path.name in PRESENTATION and "app" in path.parts:
            continue
        # Include continuation lines in closed vocabularies, even for ASCII names.
        item = before.rstrip().endswith((",", "(")) and after.lstrip().startswith((",", ")"))
        phrase = re.fullmatch(r"[a-zA-Z]+(?: +[a-zA-Z]+)+[.!?]?", value)
        if not (not value.isascii() or phrase or re.search(r"[a-zA-Z]\|[a-zA-Z]", value)
                or context or item and re.fullmatch("[a-zA-Z]+", value)):
            continue
        seen.add(index)
        statement = "\n".join(lines[index:index + token.count("\n") + 1]).strip()
        digest = sha256(statement.encode()).hexdigest()[:24]
        yield index + 1, f"{path.as_posix()} {digest}"


def lab_dependencies(path, source):
    """Keep the fixture scorer and the historical ASR experiments out of inference."""
    if path.name == "Pipeline.kt":
        source = source.partition("internal class Replay(")[2].partition("internal fun runPipeline(")[0]
        if not source:
            yield "Cannot identify the replay boundary. Review the NLU guard."
    elif path.name not in {"ChainDecoder.kt", "Session.kt", "DriveVoice.kt", "IntentBridge.kt"}:
        return
    code = TOKEN.sub("", source)
    if re.search(r"\b(?:target|Target|classify|recognize|decide|stablePair|clarifyPause|repeatPause|retryMusic|recheckOff)\s*\(", code):
        yield f"{path}: Lab scoring and phrase-specific ASR retries cannot participate in inference."


def check(root, legacy):
    remaining = Counter(legacy)
    for path in sorted(sources(root)):
        relative = path.relative_to(root)
        source = path.read_text(encoding="utf8")
        yield from lab_dependencies(relative, source)
        for number, key in findings(relative, source):
            if remaining[key]:
                remaining[key] -= 1
            else:
                yield f"{relative}:{number}: possible hardcoded NLU rule. Use model output, structured validation or UI resources."
    for key, count in remaining.items():
        if count:
            yield f"Remove {count} obsolete entries from tools/nlu_legacy.txt: {key}"


def check_parent(legacy):
    # For a pull_request merge checkout, HEAD^1 is the target branch.
    name = LEGACY.relative_to(ROOT).as_posix()
    if subprocess.check_output(["git", "rev-list", "--parents", "-n1", "HEAD"], cwd=ROOT).split()[1:]:
        if subprocess.check_output(["git", "ls-tree", "HEAD^1", "--", name], cwd=ROOT):
            old = subprocess.check_output(["git", "show", f"HEAD^1:{name}"], cwd=ROOT)
            if Counter(legacy) - Counter(old.decode().splitlines()):
                sys.exit("Do not add or replace legacy NLU exceptions.")


if __name__ == "__main__":
    legacy = LEGACY.read_text(encoding="utf8").splitlines()
    if "--check-parent" in sys.argv:
        check_parent(legacy)
    errors = list(check(ROOT, legacy))
    if errors:
        sys.exit("\n".join(errors))
    print("NLU literal check passed")
