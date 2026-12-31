"""Fast guard and staging tests. No recordings required."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from recovery_screen import extra
from stage_recovery import stage,ROOT,SRC


class Recovery(TestCase):
    def vote(self,first,second,main=.8,bed=.8,bad=None):
        def decode(x,pad):
            return second if pad!=bad else []
        return extra(first,second,[0],decode,lambda *_:(main,bed),False)[1]

    def test_three_exact_views(self):
        second=["mở","nhạc"]
        first=["x","nhạc"]
        self.assertEqual(self.vote(first,second),second)
        for pad in (520,840):
            self.assertIsNone(self.vote(first,second,bad=pad))
        for p,q in [(.799,1.),(1.,.799),(.8,float("nan"))]:
            self.assertIsNone(self.vote(first,second,p,q))

    def test_ambiguity(self):
        for verb in "dừng nghe phát ngừng không đừng hủy trợ lý ơi tắt".split():
            self.assertIsNone(self.vote([verb,"nhạc"],["mở","nhạc"]))
        self.assertIsNone(self.vote(["đừng","mở","nhạc"],["mở","nhạc"]))
        self.assertIsNone(self.vote(["chỉ","đường","đến","A"],["x","đường","đến","B"]))

    def test_stage(self):
        for apply in (True,False):
            with TemporaryDirectory() as tmp:
                snapshot=Path(tmp)/"snapshot"
                folder=snapshot/SRC
                folder.mkdir(parents=True)
                for name in ["Pipeline.kt","Evaluation.kt"]:
                    shutil.copyfile(ROOT/SRC/name,folder/name)
                stage(snapshot,apply)
                code=(folder/"Pipeline.kt").read_text(encoding="utf-8")
                self.assertIn("aligned(520) == candidateWords && aligned(840) == candidateWords",code)
                self.assertIn("!decoded.confirm && !pauseConfirmed && !recovered",code)
                self.assertIn("route == Route.FILE && profile == Profile.BACKGROUND",code)
                self.assertEqual("words = candidateWords" in code,apply)
                self.assertEqual("recoveryApplied = true" in code,apply)
                with self.assertRaises(ValueError):
                    stage(snapshot,apply)
        with self.assertRaises(ValueError):
            stage(ROOT/"snapshot")


if __name__=="__main__":
    main()
