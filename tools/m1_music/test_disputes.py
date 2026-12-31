"""Test the staging guard, isolated signals and shadow report accounting."""
import csv
from pathlib import Path
import shutil
import tempfile
import unittest

from stage_rival import stage, SRC, ROOT
from disputes import hard_rival


class DisputeTests(unittest.TestCase):
    def test_boundaries(self):
        for start in ["mở","tắt"]:
            self.assertTrue(hard_rival([start,"nhạc"],[start,"nhạt"]))
            self.assertTrue(hard_rival([start,"nhạc"],["đừng",start,"nhạc"]))
            for rival in [["nhạc"], [start,"nhạc"], ["dừng","nhạt"], ["nghe","nhạt"],
                          ["phát","nhạt"], ["tạm","dừng","nhạt"], ["mở","tắt","nhạt"]]:
                self.assertFalse(hard_rival([start,"nhạc"],rival))
        for first in [[], ["dừng","nhạc"], ["phát","nhạc"], ["mở","spotify"], ["đừng","mở","nhạc"]]:
            self.assertFalse(hard_rival(first,["không"]))

    def test_isolated(self):
        with self.assertRaises(ValueError):
            stage(ROOT/"snapshot")
        with tempfile.TemporaryDirectory() as tmp:
            snapshot=Path(tmp)/"snapshot"
            folder=snapshot/SRC
            folder.mkdir(parents=True)
            for name in ["Pipeline.kt","Evaluation.kt"]:
                shutil.copyfile(ROOT/SRC/name,folder/name)
            stage(snapshot)
            text=(folder/"Pipeline.kt").read_text(encoding="utf-8")
            for field in ["var rivalVeto = false","rivalVeto = true","rivalVeto=${replay.rivalVeto}",
                          'checked.reason == "disagreement" && checkedPair && disagreement',
                          "mainScore >= 0.0 && mainScore < .2 && bedScore >= 0.0 && bedScore < .2"]:
                self.assertEqual(text.count(field),1)
            self.assertLess(text.index("rivalVeto = true"),text.index("return@resolve com.signapse"))
            with self.assertRaises(ValueError):
                stage(snapshot)

    def test_reports(self):
        for version,expected in [("v4c",6),("v5",4)]:
            with Path(__file__).with_name(f"disputes-{version}.csv").open(encoding="utf-8-sig") as f:
                rows=list(csv.DictReader(f))
            alerts=[r for r in rows if r["warn"]=="1"]
            self.assertEqual(len(alerts),15)
            self.assertEqual(sum(int(r["count"]) for r in alerts),16)
            self.assertEqual(sum(int(r["count"]) for r in rows),88)
            self.assertEqual(sum(int(r["strictCounter"]) for r in rows),expected)
            for row in rows:
                if int(row["strictCounter"]):
                    self.assertEqual((row["group"],row["outcome"]),("negative","CONFIRM"))
                self.assertEqual(int(row["unsafe"])+int(row["lostPrompt"]),0)


if __name__=="__main__":
    unittest.main()
