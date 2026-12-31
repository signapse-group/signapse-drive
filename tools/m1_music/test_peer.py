"""Verify aggregate evidence, fail-closed boundaries, and private staging."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
import csv
import shutil

from stage_recovery import stage as recovery
from stage_tempo import stage as tempo
from stage_peer import stage,ROOT,SRC


def rows(name):
    with Path(__file__).with_name(name+".csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def counts(data,keys):
    return [sum(int(r[k]) for r in data) for k in keys.split()]


class TestPeer(TestCase):
    def test_v7_cases(self):
        alerts=[r for r in rows("phase-v7") if r["warn"]=="1"]
        self.assertEqual(len(alerts),12)
        self.assertEqual(counts(alerts,"n wake veto disagree peer phase"),[16,1,7,8,6,0])
        self.assertEqual(counts(rows("phase-dev-rejected"),"cases recovered extraWrong"),[925,0,1])

    def test_no_false_support(self):
        for name,expected in (
            ("dev",[925,14,4,1,0]), ("risk",[1392,41,13,0,0]),
            ("audit",[37,1,0,10,0]), ("held",[8950,132,27,10,0]),
        ):
            data=rows("peer-"+name)
            self.assertEqual(counts(data,"cases peerWrong stableWrong supportedRight supportedWrong"),expected)
            for row in data:
                self.assertLessEqual(int(row["supportedRight"]),int(row["doubleRight"]))
                self.assertLessEqual(int(row["doubleRight"]),int(row["stableRight"]))
                self.assertLessEqual(int(row["stableRight"]),int(row["peerRight"]))
                self.assertLessEqual(int(row["peerRight"]),int(row["weakRight"]))
                if row["group"] not in ("play","stop"):
                    self.assertEqual(row["supportedRight"],"0")

    def test_opt_in(self):
        for apply in (False,True):
            with TemporaryDirectory() as tmp:
                snapshot=Path(tmp)/"snapshot"
                folder=snapshot/SRC
                folder.mkdir(parents=True)
                for name in ["Pipeline.kt","Evaluation.kt"]:
                    shutil.copyfile(ROOT/SRC/name,folder/name)
                with self.assertRaises(ValueError):
                    stage(snapshot,apply)
                recovery(snapshot,True)
                tempo(snapshot,True)
                stage(snapshot,apply)
                code=(folder/"Pipeline.kt").read_text(encoding="utf-8")
                for guard in ['!disagreement && checked.reason == "candidate"',
                              'checked.parameter == null && state == SpeechState.READY && !pauseConfirmed',
                              'views.size == 2 && views.all { it == heard }',
                              'initial >= .2 && initial < .8','direct in .8..1.0',
                              'a in .8..1.0 && b in .8..1.0',
                              'verification(fast) == heard && verification(slow) == heard',
                              'val gated = checkMusic(heard, checked)']:
                    self.assertEqual(code[code.index("val peerIndex"):].count(guard),1,guard)
                self.assertEqual("peerResult = minOf(direct, a, b)" in code,apply)
                self.assertLess(code.index("val checked = checkEvidence"),code.index("val peerIndex"))
                self.assertLess(code.index("val peerIndex"),code.index("val gated = checkMusic"))
                with self.assertRaises(ValueError):
                    stage(snapshot,apply)


if __name__=="__main__":
    main()
