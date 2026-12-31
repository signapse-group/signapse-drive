"""Local tests require the research environment, not Android or recordings."""
from pathlib import Path
import tempfile
import unittest
import numpy as np

from compare_music import label, relative_floor
from study import acoustic, augment, read_model


class MusicStudyTests(unittest.TestCase):
    def test_features_normalized_and_finite(self):
        rng = np.random.default_rng(31)
        samples = rng.standard_normal(16000) * .1
        saved = samples.copy()
        vector = acoustic(samples)
        self.assertEqual(vector.shape, (1200,))
        self.assertTrue(np.isfinite(vector).all())
        np.testing.assert_array_equal(saved, samples)
        for n in (320, 512, 8192):
            self.assertTrue(np.isfinite(acoustic(samples[:n])).all())
        with self.assertRaises(ValueError):
            acoustic(np.zeros(1024))

    def test_includes_clean_and_six_nonidentical_variants(self):
        rng = np.random.default_rng(48)
        x = rng.normal(0,.1,6000)
        bed = rng.normal(0,.02,16000)
        variants = list(augment(x, bed, rng))
        self.assertEqual(len(variants), 7)
        self.assertEqual(len(set(v.tobytes() for v in variants)), 7)
        np.testing.assert_array_equal(x, variants[0])
        self.assertTrue(all(np.max(abs(v)) <= 1 for v in variants))

    def test_routing_and_refusal(self):
        self.assertEqual(relative_floor(np.ones(7999)), 0.)
        self.assertEqual(relative_floor(np.ones(8000)), 1.)
        self.assertEqual(relative_floor(np.zeros(8000)), 0.)
        self.assertEqual(label("không tắt nhạc".encode()), 2)
        self.assertEqual(label("TẮT NHẠC".encode()), 1)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"weights"
            path.write_bytes(bytes(16))
            with self.assertRaises(ValueError):
                read_model(path)


if __name__ == "__main__":
    unittest.main()
