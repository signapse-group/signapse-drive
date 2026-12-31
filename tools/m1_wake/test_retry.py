"""Guardrails for the opt-in wake retry. No recordings or transcripts needed."""
from pathlib import Path
import tempfile
import unittest

from dsp_dev import broadband, np
from warp_dev import warp
from stage_retry import stage, lead, stream, patch, REPO, SOURCE


class RetryTests(unittest.TestCase):
    def test_gate(self):
        self.assertFalse(broadband(np.zeros(48800,dtype="f")))
        self.assertFalse(broadband(np.sin(2*np.pi*300*np.arange(48800)/16000)))
        noisy=np.random.default_rng(9).normal(0,.1,48800)
        self.assertTrue(broadband(noisy))
        noisy[-24000:-12000]=0
        self.assertFalse(broadband(noisy))

    def test_full_window_and_tail(self):
        x=np.arange(52000,dtype="f")
        y=warp(x,19)
        self.assertEqual(len(y),54736)
        self.assertTrue(np.isfinite(y).all())
        self.assertEqual(y[0],0)
        self.assertTrue(x[-2] < y[-1] < x[-1])
        np.testing.assert_allclose(y[::20],x[:len(y[::20])*19:19])

    def test_external_only(self):
        with self.assertRaises(ValueError):
            stage(REPO)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            if root.resolve().is_relative_to(REPO):
                self.skipTest("Need external temporary directory")
            path=root/SOURCE/"WakeStream.kt"
            path.parent.mkdir(parents=True)
            src=(REPO/SOURCE/path.name).read_text(encoding="utf8")
            path.write_text(lead(stream(patch(src))),encoding="utf8")
            stage(root)
            result=path.read_text(encoding="utf8")
            self.assertIn("val direct = confirmPair(false)",result)
            self.assertIn("broadbandWake(short) && confirmPair(true)",result)
            self.assertIn("if (!wakePrefix(first.words)) return false",result)
            self.assertIn("return wakePrefix(second.words)",result)
            self.assertIn("val longHistory = fromOnset && extending",result)
            with self.assertRaises(ValueError):
                stage(root)


if __name__=="__main__":
    unittest.main()
