from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check_nlu as guard


class NluPolicy(unittest.TestCase):
    def test_replay_cannot_consult_reference_or_legacy_retries(self):
        path = Path("app/src/main/java/Pipeline.kt")
        for call in ("target(words)", "classify(text)", "repeatPause(audio, views, retry)"):
            source = f"internal class Replay() {{ val result = {call} }}\ninternal fun runPipeline()"
            self.assertTrue(list(guard.lab_dependencies(path, source)))
        source = "internal class Replay() {}\ninternal fun runPipeline() = target(expected)"
        self.assertFalse(list(guard.lab_dependencies(path, source)))

    def test_literal_rules(self):
        for snippet in [
            'if (text == "mở nhạc đi") play()',
            'val rule = Regex("""^(mo|bat).*nhac$""")',
            'val rule = """mo nhac""".toRegex()',
            'val cities = setOf(\n "Bắc Giang",\n "Hanoi"\n)',
            'val names = listOf("mở", "nhạc")',
            'if (text.contains("spotify")) launch()',
            'when (text) { "tắt nhạc" -> stop() }',
            r'val word = "m\u1edf"',
            'val phrase = """mở\nnhạc"""',
            'if (text.equals("mo nhac")) return PLAY;',
        ]:
            with self.subTest(snippet=snippet):
                self.assertTrue(list(guard.findings(Path("intent/New.kt"), snippet)))

    def test_no_semantic_baseline_or_hidden_rule_after_status_check(self):
        for entry in guard.LEGACY.read_text(encoding="utf8").splitlines():
            self.assertFalse(entry.startswith("intent/"))
        for filename in ["v2/IntentVi.kt", "v3/Fusion.kt", "bridge/Evidence.kt", "cascade/Cascade.kt"]:
            fragment = 'if (d.reason == "candidate" && text == "mở nhạc") play()'
            self.assertTrue(list(guard.findings(Path("intent") / filename, fragment)))

    def test_technical_checks_and_comments(self):
        source = """
            // Regex("mở nhạc")
            /* if (text == "đà nẵng") */
            if (decision.label == "SET_VOLUME" && level in 0..100) apply(level)
            val model = File(dir, "model.onnx")
            val allowed = setOf("PLAY_MUSIC", "NAVIGATE")
        """
        self.assertFalse(list(guard.findings(Path("intent/Policy.kt"), source)))

    def test_new_files_and_legacy_limits(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            rule = 'if (text == "mở nhạc") play()\n'
            path = root / "intent/v4/New.kt"
            path.parent.mkdir(parents=True)
            path.write_text(rule, encoding="utf8")
            legacy = [key for _, key in guard.findings(path.relative_to(root), rule)]
            self.assertEqual(list(guard.check(root, legacy)), [])
            path.write_text(rule * 2, encoding="utf8")
            self.assertIn("New.kt:2", next(guard.check(root, legacy)))
            path.write_text(rule.replace("mở", "bật"), encoding="utf8")
            self.assertIn("New.kt:1", next(guard.check(root, legacy)))
            path.unlink()
            self.assertIn("obsolete", next(guard.check(root, legacy)))
            for folder in ["app/src/test", "app/src/androidTest", "app/src/main"]:
                target = root / folder / "java/New.java"
                target.parent.mkdir(parents=True)
                target.write_text(rule, encoding="utf8")
            errors = list(guard.check(root, []))
            self.assertEqual(len(errors), 1)
            self.assertIn("main", errors[0])

    @patch("check_nlu.subprocess.check_output")
    def test_baseline_can_only_shrink(self, git):
        for entries in [[], ["old"], ["new"], ["old", "old"]]:
            git.side_effect = [b"head parent", b"blob", b"old\n"]
            if entries in ([], ["old"]):
                guard.check_parent(entries)
            else:
                with self.assertRaises(SystemExit):
                    guard.check_parent(entries)
