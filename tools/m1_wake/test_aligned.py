"""Ensure the opt-in stage neither rewrites real app files nor changes PREFIX defaults."""
import csv
from pathlib import Path
import tempfile
import unittest
from stage_aligned import HERE, REPO, SOURCE, stage, patch
from stage_lead import stage as add_lead


class AlignmentStage(unittest.TestCase):
    def test_dev_replays(self):
        with (REPO/"emulator/M1-stream-r-humandev.csv").open(encoding="utf-8-sig") as f:
            pins = {r["block"]:r["inputSha"] for r in csv.DictReader(f)}
        for name, expected in [
            ("baseline-dev-first", (39,31,1,235,25)),
            ("aligned-dev-first", (42,34,1,232,26)),
            ("lead-dev", (42,34,0,232,27)),
        ]:
            with (HERE/(name+".csv")).open(encoding="utf-8-sig") as f:
                data = [r for r in csv.DictReader(f) if r["block"].startswith("humandev")]
            self.assertEqual(len(data),4)
            self.assertEqual({r["block"]:r["inputSha"] for r in data},pins)
            hits = {r["block"]:int(r["hits"]) for r in data}
            totals = [sum(int(r[k]) for r in data) for k in ("false","asrCalls","loads")]
            self.assertEqual((hits["humandev"],hits["humandevnoise"],*totals),expected)

    def test_source_forbidden(self):
        with self.assertRaises(ValueError):
            stage(REPO)

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            if root.resolve().is_relative_to(REPO):
                self.skipTest("No external temporary directory")
            src = root/SOURCE
            src.mkdir(parents=True)
            w, h = src/"WakeStream.kt", src/"HybridWake.kt"
            w.write_text(patch((REPO/SOURCE/w.name).read_text(encoding="utf8")), encoding="utf8")
            h.write_text((HERE/h.name).read_text(encoding="utf8"), encoding="utf8")
            stage(root)
            self.assertIn("private val align: Boolean = false", h.read_text(encoding="utf8"))
            stream = w.read_text(encoding="utf8")
            self.assertEqual(stream.count("align = true"), 1)
            self.assertIn("start < lastWake + 200", stream)
            self.assertIn("start >= lastWake + 200", stream)
            self.assertEqual(stream.count("wakePrefix("), 3)
            with self.assertRaises(ValueError):
                stage(root)
            add_lead(root)
            stream = w.read_text(encoding="utf8")
            self.assertIn("val longHistory = fromOnset && extending", stream)
            self.assertIn("val history = if (longHistory) 150 else 80", stream)
            with self.assertRaises(ValueError):
                add_lead(root)


if __name__ == "__main__":
    unittest.main()
