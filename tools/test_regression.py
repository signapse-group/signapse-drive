"""CI runs synthetic decisions only. No audio, model or Android environment needed."""
import unittest
from collections import Counter
from pathlib import Path

from regression import MATCH, annotations, category, condition, score


def case(i, accepted=False, **options):
    row = dict(caseId=str(i), durationMs="800", positive=True, parameter=False, words="2", asrUs=100, errors=0,
               keyword=False, wakeVerified=False, labelOk=accepted, unsafe=False,
               outcome="ACCEPT" if accepted else "REJECT")
    row.update(options)
    return row


class RegressionTest(unittest.TestCase):
    def setUp(self):
        self.rows = [case(0, True), case(1), case(2, positive=False),
                     case(3, outcome="CONFIRM"), case(4), case(5, True, parameter=True)]
        self.meta = dict.fromkeys(MATCH, "unchanged")
        self.meta["route"] = "FILE"
        self.meta["annotations"] = annotations(self.rows)
        self.ref = dict(self.meta, fixture="scenario", groups="TTNCBD", outcomes="ARRCRA")

    def compare(self, **meta):
        return {r["group"]: r for r in score(self.ref, dict(self.meta, **meta), self.rows)}

    def test_conditional_rates(self):
        self.rows[1].update(outcome="CONFIRM")
        self.rows[2].update(outcome="CONFIRM")
        detail = self.compare()
        self.assertEqual(detail["stop"]["status"], "WARN")
        self.assertEqual(detail["stop"]["eligible"], 2)
        self.assertEqual(detail["stop"]["extraAfter"], 1)
        self.assertEqual(detail["negative"]["negativePrompts"], 1)
        self.assertEqual(detail["confirm"]["requiredPrompts"], 1)
        self.assertEqual(sum(s["eligible"] for s in detail.values()), 3)
        self.assertEqual(sum(s["extraAfter"] for s in detail.values()), 1)
        self.assertEqual(detail["confirm"]["status"], "OK")
        self.assertEqual(detail["negative"]["status"], "OK")

    def test_word_error_denominator_excludes_silence_and_failed_triggers(self):
        self.rows[0].update(errors=1)
        self.rows[1].update(asrUs=0, errors=2)
        group = self.compare()["stop"]
        self.assertEqual((group["cases"], group["decoded"], group["decodedWords"],
                          group["decodedErrors"], group["exact"]), (2, 1, 2, 1, 0))
        self.assertEqual(self.compare()["confirm"]["exactHeld"], 1)
        self.ref["route"] = self.meta["route"] = "WAKE"
        self.assertEqual(self.compare()["stop"]["decoded"], 0)

    def test_cannot_offset_lost_and_gained_with_another_group(self):
        self.rows[5].update(labelOk=False, outcome="REJECT")
        self.rows[1] = case(1, True)
        detail = self.compare()
        self.assertEqual(detail["stop"]["gained"], 1)
        self.assertEqual(detail["navigation"]["lostIds"], "5")
        self.assertEqual(detail["navigation"]["status"], "WARN")

    def test_unsafe_even_if_label_was_correct(self):
        for index, key, g, values in [
            (0, "wrongAction", "stop", dict(unsafe=True, labelOk=False)),
            (2, "falseActions", "negative", dict(unsafe=True, outcome="ACCEPT")),
            (2, "falseWake", "negative", dict(wakeVerified=True)),
            (3, "bypass", "confirm", dict(outcome="ACCEPT", labelOk=True)),
            (4, "bypass", "conflict", dict(outcome="ACCEPT", labelOk=True)),
            (5, "wrongSlot", "navigation", dict(unsafe=True))]:
            with self.subTest(key=key, group=g):
                prior = self.rows[index]
                self.rows[index] = dict(prior, **values)
                result = self.compare()[g]
                self.assertEqual((result["status"], result[key], result["blockedIds"]),
                                 ("BLOCK", 1, str(index)))
                self.rows[index] = prior

    def test_comparison_requires_same_setup_and_order(self):
        for key in MATCH:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.compare(**{key: "changed"})
        self.assertNotEqual(annotations(self.rows), annotations(self.rows[::-1]))
        for change in [dict(groups="TTNCBX"), dict(outcomes="ARRARA"),
                       dict(groups="TTN"), dict(outcomes="ARRC")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                list(score(dict(self.ref, **change), self.meta, self.rows))

    def test_prompt_policy_and_background(self):
        for text, expected in [("dừng nhạc!", "C"), ("tẮt nhạc", "T"), ("mở nhạc", "P"),
                               ("dừng phát nhạc", "B"), ("mở bản đồ", "A"), ("bài trước", "M"),
                               ("về nhà", "D"), ("tăng âm lượng", "V")]:
            self.assertEqual(category(text, case(0)), expected)
        self.assertEqual(category("trợ lý ơi tắt nhạc", case(0, keyword=True)), "C")
        self.assertEqual(category("đừng tắt nhạc", case(0, positive=False)), "N")
        self.assertEqual(condition("vkyc-track2-10db"), "music10")
        self.assertEqual(condition("vkyc-music0"), "music0")
        self.assertEqual(condition("field-noise3"), "fieldNoise")


class FrozenReferenceTest(unittest.TestCase):
    def test_reference_decisions_and_no_reuse(self):
        import csv
        path = Path(__file__).resolve().parents[1] / "emulator/M1-baseline.csv"
        with path.open(encoding="utf-8-sig", newline="") as f:
            runs = list(csv.DictReader(f))
        self.assertEqual(len(runs), 66)
        self.assertEqual(len({r["inputSha"] for r in runs}), 66)
        self.assertEqual(len({r["apk"] for r in runs}), 1)
        total = Counter()
        for row in runs:
            self.assertEqual(row["profile"], "REPEAT")
            self.assertEqual(len(row["groups"]), len(row["outcomes"]))
            for group, decision in zip(row["groups"], row["outcomes"]):
                if group in "CBN":
                    self.assertNotEqual(decision, "A")
                total[group] += 1
        self.assertEqual(sum(total.values()), 4959)
        self.assertEqual((total["N"], total["B"], total["C"]), (3655, 9, 26))


if __name__ == "__main__":
    unittest.main()
