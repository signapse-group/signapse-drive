import unittest

from stream_report import compare_inputs, human_report, report


class StreamReportTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(block=f"negative{i:02}", apk="A"*64, inputSha=f"{i:064x}", model="vi-opt",
                 firmware="API33", sdk="33", abi="x86_64", keepSeconds=5, streamSeconds=1800,
                 candidates=12, verified=0, hitSlots=0, loads=10, cpuMs=18000, wallMs=19000,
                 coldMs=13000, mutedTicks=0, standbyKiB=45000, pssKiB=123000, residentTicks=9000,
                 activeMaxKiB=210000, maxColdMs=1600, extensions=1, rechecks=1, playbackHits=0)
            for i in range(4)
        ]

    def test_retention_is_two_hours(self):
        res, failures = report(self.rows, retention=True)
        self.assertEqual((res["seconds"], res["candidates"], res["loads"]), (7200, 48, 40))
        self.assertEqual((res["normalizedCpuPct"], res["residentPct"], failures), (1, 5, 0))
        with self.assertRaises(ValueError):
            report(self.rows)

    def test_mixed_runs_and_impossible_counts_fail(self):
        for key, value in (("block", "negative00"), ("inputSha", "0"*64), ("apk", "B"*64),
                           ("keepSeconds", 60), ("streamSeconds", 1799), ("verified", 13),
                           ("loads", 14), ("residentTicks", 180001), ("rechecks", 2),
                           ("mutedTicks", 20), ("playbackHits", 1), ("filtered", 3), ("extra", 13)):
            with self.subTest(key=key):
                rows = [dict(r) for r in self.rows]
                rows[1][key] = value
                with self.assertRaises(ValueError):
                    report(rows, retention=True)

    def test_every_unexpected_detection_is_counted(self):
        self.rows[0].update(verified=2, hitSlots=1)
        res, failures = report(self.rows, retention=True)
        self.assertEqual((res["speechWakes"], failures), (2, 2))

    def test_pairs_match_the_same_audio_and_one_fixed_setting(self):
        other = [dict(r, apk="C"*64, bandCheck=1, bandRejected=0) for r in reversed(self.rows)]
        compare_inputs([self.rows, other])
        with self.assertRaises(ValueError):
            compare_inputs([self.rows, other], retention=True)
        other[0]["inputSha"] = "b"*64
        with self.assertRaises(ValueError):
            compare_inputs([self.rows, other])
        other = [dict(r, keepSeconds=60) for r in self.rows]
        compare_inputs([self.rows, other], retention=True)
        with self.assertRaises(ValueError):
            compare_inputs([self.rows, other])
        other[0]["bandCheck"] = 1
        with self.assertRaises(ValueError):
            report(other, retention=True)

    def test_rejected_matches_and_no_asr_loads(self):
        for row in self.rows:
            row.update(bandCheck=1, bandRejected=4, filtered=12, loads=0, extensions=0, rechecks=0,
                       coldMs=0, residentTicks=0, activeMaxKiB=0, maxColdMs=0)
        result, fails = report(self.rows, retention=True)
        self.assertEqual((result["bandRejected"], result["loads"], fails), (16, 0, 0))
        self.rows[0]["bandRejected"] = 13
        with self.assertRaises(ValueError):
            report(self.rows, retention=True)
        self.rows[0].update(bandRejected=0, bandCheck=0)
        with self.assertRaises(ValueError):
            report(self.rows, retention=True)

    def test_human_false_wakes_include_wrong_window_and_duplicate(self):
        names = ["human", "humannoise", "humanother", "humanothernoise"]
        rows = [dict(r, block=name, streamSeconds=640, bandCheck=1, bandRejected=0, filtered=1,
                     expectedSlots=0 if "other" in name else 56, matchedSlots=0)
                for r, name in zip(self.rows, names)]
        rows[0].update(matchedSlots=1, hitSlots=2, verified=3)
        rows[2].update(verified=1, hitSlots=1)
        summary, errors = human_report(rows)
        self.assertEqual((summary["original"], summary["extraOnCalls"], errors), (1, 2, 3))
        rows[2].update(matchedSlots=1)
        with self.assertRaises(ValueError):
            human_report(rows)

    def test_onset_detections_require_a_recheck(self):
        for row in self.rows:
            row.update(bandCheck=1, bandRejected=0, onsetCheck=1, onsetTests=8,
                       onsetCandidates=3, onsetConfirmed=0)
        summary, errors = report(self.rows, retention=True)
        self.assertEqual((summary["onsetTests"], summary["onsetCandidates"], errors), (32, 12, 0))
        self.rows[0].update(onsetConfirmed=1, verified=1, rechecks=0)
        with self.assertRaises(ValueError):
            report(self.rows, retention=True)
        self.rows[0].update(rechecks=1, traceSamples=100)
        with self.assertRaises(ValueError):
            report(self.rows, retention=True)

    def test_development_can_compare_two_verifiers_without_changing_sources(self):
        names = ["humandev", "humandevnoise", "humandevother", "humandevothernoise"]
        rows = [dict(r, block=name, streamSeconds=640, bandCheck=1, bandRejected=0, filtered=1,
                     expectedSlots=0 if "other" in name else 56, matchedSlots=0)
                for r, name in zip(self.rows, names)]
        self.assertEqual(human_report(rows)[0]["split"], "dev")
        r4 = [dict(r, model="vi-r4-opt") for r in rows]
        with self.assertRaises(ValueError):
            compare_inputs([rows, r4])
        compare_inputs([rows, r4], models=True)
        r4[0]["inputSha"] = "c"*64
        with self.assertRaises(ValueError):
            compare_inputs([rows, r4], models=True)
        rows[0]["block"] = "human"
        with self.assertRaises(ValueError):
            human_report(rows)
