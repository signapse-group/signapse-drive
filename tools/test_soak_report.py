import unittest

from soak_report import SNAPSHOTS, parse_progress, trend


class SoakTests(unittest.TestCase):
    def setUp(self):
        def commands(n):
            return 12*(n//20)+min(n%20, 12)
        self.data = [dict(soakSeconds=7200, wallMs=(n-1)*5000+100, cases=n,
                          commands=commands(n), correct=commands(n)//2, unsafe=0,
                          expired=0, p95Us=100000, cpuMs=100*n, warmKiB=200000,
                          after50KiB=201000 if n >= 50 else 0, peakKiB=202000, lastKiB=200500)
                     for n in SNAPSHOTS]
        self.final = dict(self.data[-1], route="FILE", apk="A"*64, inputSha="B"*64,
                          wallMs=7200000, releasedPssKiB=120000, idle60PssKiB=110000)

    def test_cumulative_computation_keeps_final_sample_separate(self):
        rows = list(trend(self.final, self.data))
        self.assertEqual(len(rows), 27)
        self.assertEqual(rows[-1]["phase"], "end")
        self.assertEqual(rows[-1]["cumulativeCpuPct"], 2)
        self.assertEqual(rows[-1]["pssChangePct"], .25)

    def test_reject_missing_samples_unsafe_or_changed_counters(self):
        with self.assertRaises(ValueError):
            list(trend(self.final, self.data[1:]))
        for key, invalid in (("unsafe", 1), ("expired", 1), ("cpuMs", 1), ("wallMs", 7199999),
                             ("warmKiB", 203000), ("idle60PssKiB", 0), ("commands", 860)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                list(trend(dict(self.final, **{key: invalid}), self.data))
        with self.assertRaises(ValueError):
            list(parse_progress(["progress cases=10 cases=20"]))
