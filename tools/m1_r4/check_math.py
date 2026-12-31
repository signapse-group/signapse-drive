"""Numerical checks for the optional training environment, no models required."""
from train import alignment, loss, TARGET
import itertools
import unittest

import numpy as np


class LatticeTest(unittest.TestCase):
    def test_likelihood_and_arc_marginals(self):
        rng = np.random.default_rng(42)
        blank = -rng.uniform(1, 3, (5, 3))
        emit = -rng.uniform(1, 3, (5, 2))
        z, p0, p1 = alignment(blank, emit)
        brute = 0.
        for positions in itertools.combinations(range(5), 2):
            state = score = 0
            for t in range(5):
                score += emit[t, state] if t in positions else blank[t, state]
                state += t in positions
            brute += np.exp(score)
        self.assertAlmostEqual(z, np.log(brute))
        np.testing.assert_allclose(p0.sum(1) + p1.sum(1), 1.)
        np.testing.assert_allclose(p1.sum(0), 1.)
        with self.assertRaises(ValueError):
            alignment(blank[:1], emit[:1])

    def test_gradients_for_matching_and_nonmatching_words(self):
        rng = np.random.default_rng(114)
        row = dict(h=rng.normal(size=(6, 3, 4)), selected=rng.normal(size=(6, 3, len(TARGET))),
                   emitted=np.zeros((6, 2)), other=np.full((6, 3), 3.0),
                   blank=np.zeros((6, 3)), mapping=np.array([[0, 2]]))
        update = np.zeros((5, len(TARGET)))
        _, grad = loss(row, update)
        for index in np.ndindex(update.shape):
            delta = np.zeros_like(update)
            delta[index] = 1e-5
            numerical = (loss(row, update+delta)[0]-loss(row, update-delta)[0]) / 2e-5
            self.assertAlmostEqual(grad[index], numerical, places=7)


if __name__ == "__main__":
    unittest.main()
