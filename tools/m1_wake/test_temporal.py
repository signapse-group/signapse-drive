"""Local tests in the numeric research venv. No audio or inference assets needed."""
import unittest
from unittest.mock import patch
import numpy as np
import screen
from report import union_bounds
from temporal import SAMPLES, normalize, spectrum, network, weights, backward


class TemporalTests(unittest.TestCase):
    def test_bounds_are_not_summed_detection_counts(self):
        trial = dict(block="human", expected=56, hits=33, rHits=24, rFalse=0,
                     **{"false": 0}, inputSha="0"*64)
        bounds = union_bounds(trial)
        self.assertEqual((bounds["minUnion"], bounds["maxUnion"]), (33, 56))
        self.assertEqual((bounds["minOverlap"], bounds["maxOverlap"]), (1, 24))
        self.assertIsNone(union_bounds(dict(trial, rFalse=1)))
        with self.assertRaises(ValueError):
            union_bounds(dict(trial, hits=57))

    def test_chunked_scores_match_independent_windows(self):
        rng = np.random.default_rng(71)
        x = rng.standard_normal(SAMPLES + screen.STEP*132).astype("f")
        p = weights(rng)
        s = list(screen.scores(x, [np.zeros(24, "f"), np.ones(24, "f"), *p]))
        self.assertEqual(len(s), 133)
        for i in [0, 49, 127, 128, 132]:
            start = i*screen.STEP
            f = normalize(spectrum(x[start:start+SAMPLES])[None, :, :])
            self.assertAlmostEqual(network(f, p)[0][0, 0], s[i], places=5)

    def test_residual_gradients_match_finite_difference(self):
        rng = np.random.default_rng(72)
        x = rng.standard_normal((2, 64, 24))
        p = [w.astype("d") for w in weights(rng)]
        prob, cache = network(x, p)
        d = prob.copy()
        d[:, 0] -= 1
        grads = backward(cache, p, d)
        for k in range(0, len(p), 2):
            j = np.argmax(abs(grads[k]))
            original = p[k].flat[j]
            def loss(step):
                p[k].flat[j] = original + step
                return -np.log(network(x, p)[0][:, 0]).sum()
            numerical = (loss(1e-6) - loss(-1e-6))/2e-6
            p[k].flat[j] = original
            self.assertAlmostEqual(grads[k].flat[j], numerical, places=4)

    @patch("screen.scores", return_value=[.999, .999, .999])
    def test_second_verification_and_playback_veto(self, _):
        audio = np.ones(64000, "f")
        audio[:4800] = 0
        with patch("screen.confirm", side_effect=[True, False]) as rec:
            self.assertFalse(screen.detect(audio, None, None, None)[0])
            self.assertEqual(rec.call_count, 2)
        with patch("screen.confirm", return_value=True) as rec:
            self.assertFalse(screen.detect(audio, np.ones(400, bool), None, None)[0])
            rec.assert_not_called()
            self.assertEqual(len(screen.detect(audio, None, None, None)[0]), 1)
            self.assertEqual(rec.call_count, 2)

    def test_isolated_spike_and_prior_speech_are_vetoed(self):
        x = np.zeros(64000, "f")
        x[24000:] = 1
        self.assertTrue(screen.quiet_entry(x, 24000))
        x[:1600] = .5
        self.assertFalse(screen.quiet_entry(x, 24000))
        with patch("screen.scores", return_value=[.999, .94, .999]):
            with patch("screen.confirm", return_value=True) as rec:
                self.assertFalse(screen.detect(x, None, None, None)[0])
                rec.assert_not_called()


if __name__ == "__main__":
    unittest.main()
