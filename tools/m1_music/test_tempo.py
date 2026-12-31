"""Audit the paired opportunity counts only. No audio or candidate execution."""
import csv
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from stage_recovery import stage as recovery
from stage_tempo import stage, SRC, ROOT


class TestTempo(unittest.TestCase):
    def test_opportunities(self):
        with Path(__file__).with_name("disputes-v6.csv").open(encoding="utf-8-sig") as f:
            rows=list(csv.DictReader(f))
        warn=[r for r in rows if r["warn"]=="1"]
        def count(data,keys):
            return [sum(int(r[k]) for r in data) for k in keys.split()]
        self.assertEqual(len(warn),13)
        self.assertEqual(count(warn,"n wake acousticVeto disagree headOnly tailOnly both"),[17,1,7,9,1,6,2])
        self.assertEqual(count(warn,"dual main low eligible calls supported stretchCalls stretchSupported wrong"),
                         [6,1,2,2,2,0,3,1,0])
        self.assertEqual(count(rows,"disagree eligible stretchSupported wrong"),[71,2,1,0])
        self.assertEqual([(r["fixture"],r["outcome"]) for r in rows if int(r["stretchSupported"])],
                         [("vkyc-unseen1","CONFIRM")])

    def test_staging(self):
        for apply in (False,True):
            with TemporaryDirectory() as tmp:
                snap=Path(tmp)/"snapshot"
                dst=snap/SRC
                dst.mkdir(parents=True)
                for name in ["Pipeline.kt","Evaluation.kt"]:
                    shutil.copyfile(ROOT/SRC/name,dst/name)
                with self.assertRaises(ValueError):
                    stage(snap,apply)
                recovery(snap,True)
                stage(snap,apply)
                text=(dst/"Pipeline.kt").read_text(encoding="utf-8")
                self.assertEqual("tempoApplied = true" in text,apply)
                self.assertIn("direct in .8..1.0 && mixed in .8..1.0",text)
                self.assertIn("agrees(95) && agrees(105)",text)
                self.assertIn("!pauseConfirmed && !recovered && !recoveryChecked",text)
                self.assertIn("if (profile == Profile.BACKGROUND && route == Route.FILE && !joined",text)
                self.assertEqual(text.count("val gated = checkMusic"),1)
                self.assertLess(text.index("tempoSupported = true"),text.index("val gated = checkMusic"))
                with self.assertRaises(ValueError):
                    stage(snap,apply)


if __name__=="__main__":
    unittest.main()
