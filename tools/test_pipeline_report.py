"""Negative tests for the Lab score reader, independent of runtime models."""
from pathlib import Path
import csv
import hashlib
import tempfile
import unittest

from pipeline_report import parse, pause_groups, repeated, require_field
from paired_report import changes, compare, index
from unittest.mock import patch


class PipelineReportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.txt"
        self.sample = (
            "model=vi threads=1\nprofile=BEAM16\nroute=FILE\n"
            "caseId=0 state=READY outcome=ACCEPT positive=true parameter=false "
            "labelOk=true correct=true unsafe=false keyword=false wakeVerified=false\n"
            "releasedPssKiB=100000\n"
        )

    def test_valid(self):
        self.path.write_text(self.sample)
        _, _, loaded, cases = parse(self.path)
        self.assertEqual(len(cases), 1)
        self.assertEqual(loaded["releasedPssKiB"], "100000")
        self.assertTrue(cases[0]["correct"])

    def test_malformed(self):
        for old, new in [
            ("caseId=0", "caseId=2"),
            ("correct=true", "correct=false"),
            ("unsafe=false", "unsafe=true"),
            ("labelOk=true", "labelOk=no"),
            ("positive=true", "positive=false"),
            ("state=READY", "state=CONFIRM"),
            ("outcome=ACCEPT", "outcome=REJECT"),
            ("route=FILE", "route=WAKE"),
            ("wakeVerified=false", "wakeVerified=true"),
            ("state=READY", "state=READY acousticVeto=true"),
            ("state=READY", "state=READY pauseRetry=true pauseConfirmed=true"),
            ("threads=1", "threads=1 arenaDisabled=2"),
            ("threads=1", "threads=1 traceSamples=50"),
            ("correct=true", "correct=true correct=true"),
        ]:
            with self.subTest(new=new):
                self.path.write_text(self.sample.replace(old, new))
                with self.assertRaises(ValueError):
                    parse(self.path)

    def test_wrong_slot_stays_unsafe(self):
        text = self.sample.replace("parameter=false", "parameter=true")
        self.path.write_text(text.replace("correct=true unsafe=false", "correct=false unsafe=true"))
        _, _, _, rows = parse(self.path)
        self.assertTrue(rows[0]["unsafe"])
        self.assertFalse(rows[0]["correct"])

    def test_repeat_statistics_are_per_utterance_and_bound_to_inputs(self):
        folder = self.path.parent
        meta = []
        for run in range(10):
            name = f"timing-{run:02}"
            path = folder / (name + ".txt")
            rows = [
                "model=vi threads=1 verifyMs=1 loadMs=5 verifyCpuMs=1 loadCpuMs=4 "
                "verifyWaitMs=0 loadWaitMs=1 verifyReadKiB=0 loadReadKiB=0",
                "profile=COMPACT", f"route=FILE nluLoadMs=2 chainReadyMs={10+run} loadedPssKiB=180000"
            ]
            for i in range(5):
                # Cold case and VAD-only case must not enter the warm distribution.
                rows.append(f"caseId={i} state={'NO_SPEECH' if i == 4 else 'READY'} "
                            f"outcome=REJECT positive=false parameter=false labelOk=false correct=false "
                            f"unsafe=false keyword=false wakeVerified=false errors=1 durationMs=1000 "
                            f"asrUs={0 if i == 4 else 80000} verifyUs=20000 "
                            f"totalUs={200000 if 1 <= i <= 3 else 600000} cpuMs=100 "
                            f"pssKiB=200000 nluUs=0 vadUs=1")
            path.write_text("\n".join(rows + ["releasedPssKiB=110000"]))
            meta.append(dict(batch=name, inputSha="a", apk="b", abi="x86_64", sdk="33", revision="c",
                             firmware="d", unsafe=0, reportSha=hashlib.sha256(path.read_bytes()).hexdigest()))

        def write_index():
            with (folder / "manifest.csv").open("w", newline="") as file:
                out = csv.DictWriter(file, fieldnames=meta[0])
                out.writeheader()
                out.writerows(meta)

        write_index()
        result, = repeated(folder, 10)
        self.assertEqual((result["warm"], result["warmP95Ms"], result["coldFirstP95Ms"]), (30, 200, 619))
        self.assertEqual((result["asrRtfP95"], result["chainRtfP95"]), (.1, .2))
        self.assertEqual(result["slowest"], "timing-09")
        with self.assertRaises(ValueError):
            list(repeated(folder, 9))
        meta[-1]["inputSha"] = "changed"
        write_index()
        with self.assertRaises(ValueError):
            list(repeated(folder, 10))
        meta[-1]["inputSha"] = "a"
        write_index()
        path.write_text("tampered")
        with self.assertRaises(ValueError):
            list(repeated(folder, 10))

    def test_field_gate_excludes_pilots_and_cannot_pool_conditions(self):
        quiet = dict(batch="field-quiet3-vi-COMPACT-1-01", model="vi", profile="COMPACT", threads="1",
                     route="FILE", commands=50, negatives=10, count=60, correct=48, inputSha="a",
                     apk="b", abi="x86_64", firmware="c", acoustic="true", wrong=0, falseActions=0, falseWake=0)
        noisy = dict(quiet, batch="field-noise3-vi-COMPACT-1-01", inputSha="d", correct=45)
        require_field([quiet, noisy])
        for change in (dict(correct=44), dict(wrong=1), dict(falseActions=1), dict(model="vi-r4"),
                       dict(inputSha="a"), dict(batch="field-pilotnoise-vi-COMPACT-1-01")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                require_field([dict(quiet, correct=50), dict(noisy, **change)])
        with self.assertRaises(ValueError):
            require_field([dict(quiet, correct=47), dict(noisy, correct=50)])
        with self.assertRaises(ValueError):
            require_field([quiet])

    def test_pause_study_keeps_one_reference_and_six_sets_of_variants(self):
        cases = [dict(positive=True, words="2", caseId=i) for i in range(25)]
        groups = list(pause_groups(cases))
        self.assertEqual([name for name, _ in groups],
                         ["original", "noise20", "noise10", "noise0", "music20", "music10", "music0"])
        self.assertEqual([len(rows) for _, rows in groups], [1, 4, 4, 4, 4, 4, 4])
        self.assertEqual([case for _, group in groups for case in group], cases)
        with self.assertRaises(ValueError):
            list(pause_groups(cases[1:]))

    def test_paired_counts_cannot_hide_a_regression(self):
        first = dict(caseId=0, words=2, durationMs=700, outcome="ACCEPT", positive=True,
                     parameter=False, keyword=False, wakeVerified=False, correct=True, unsafe=False)
        second = dict(first, caseId=1, outcome="REJECT", correct=False)
        left = [first, second]
        right = [dict(second, caseId=0), dict(first, caseId=1)]
        diff = changes(left, right)
        self.assertEqual((diff["gained"], diff["lost"], diff["changedOutcomes"]), (1, 1, 2))
        with self.assertRaises(ValueError):
            changes(left, right[::-1])
        with self.assertRaises(ValueError):
            changes(left, [first])

    def test_comparing_encoders_requires_an_explicit_pair(self):
        row = dict(inputSha="original", model="vi-r4-opt", profile="REPEAT", threads=1,
                   route="FILE", enrollmentSha="", firmware="test", abi="x86_64", sdk=33)
        with patch("paired_report.from_folder", return_value=[row, dict(row, model="vi-r4-ort")]):
            self.assertEqual(len(index(self.path.parent)), 2)
            a = index(self.path.parent, model="vi-r4-opt")
            b = index(self.path.parent, model="vi-r4-ort")
            self.assertEqual(a.keys(), b.keys())
            self.assertNotEqual(a, b)
            with self.assertRaises(ValueError):
                list(compare(self.path.parent, self.path.parent, before_model="vi-r4-opt"))
            with self.assertRaises(ValueError):
                index(self.path.parent, model="missing")


if __name__ == "__main__":
    unittest.main()
