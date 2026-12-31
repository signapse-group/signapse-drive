"""Verify the delayed ONSET replay is isolated and cannot read outside its history."""
from pathlib import Path
import tempfile
import unittest

from stage_context import REPO,SOURCE,patch,stream,lead,retry,stage


class ContextTests(unittest.TestCase):
    def test_history(self):
        # 150 ticks of prior history and a second window ending at +255 ticks.
        for onset in range(1000):
            current=onset+255
            end=((current-1)%410+411)*160
            n=min(current,405)*160
            self.assertEqual(n,(current-max(0,onset-150))*160)
            self.assertGreaterEqual(end-n,0)
            self.assertLessEqual(end,820*160)
            self.assertLessEqual(((n-1)*20+18)//19,68211)

    def test_stage(self):
        with self.assertRaises(ValueError):
            stage(REPO)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            if root.resolve().is_relative_to(REPO):
                self.skipTest("Private folder required")
            path=root/SOURCE/"WakeStream.kt"
            path.parent.mkdir(parents=True)
            src=(REPO/SOURCE/path.name).read_text(encoding="utf8")
            path.write_text(retry(lead(stream(patch(src)))),encoding="utf8")
            stage(root)
            actual=path.read_text(encoding="utf8")
            self.assertIn("if (!wakePrefix(first.words)) return false",actual)
            self.assertIn("return wakePrefix(second.words)",actual)
            self.assertIn("temporal?.reset()\n                    delayed = -1",actual)
            self.assertIn("if (cnn >= lastWake + 200 && cnn >= 0)",actual)
            self.assertIn("val defer = liveContext && noisy && tick+80 < ticks",actual)
            with self.assertRaises(ValueError):
                stage(root)


if __name__=="__main__":
    unittest.main()
