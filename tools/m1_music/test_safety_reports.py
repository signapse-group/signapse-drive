"""Quick integrity checks on aggregate reports. No Lab recordings or model required."""
import csv
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


def rows(name):
    with name.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class SafetyReports(unittest.TestCase):
    def test_warning_deltas(self):
        ref = rows(HERE.parents[1]/"emulator/M1-r4-v3-diff.csv")
        expected = {(r["fixture"],r["group"]): r for r in ref if r["reference"]=="R"}
        changes = rows(HERE/"prompts-v3.csv")
        observed = {(r["fixture"],r["group"]): r for r in changes}
        self.assertEqual(len(observed),len(changes))
        self.assertTrue(observed.keys() <= expected.keys())
        for key, r in expected.items():
            delta = observed.get(key,{})
            self.assertEqual(r["status"],delta.get("status","OK"))
            self.assertEqual(sum(int(r[k])-int(r[k+"Before"]) for k in
                                 ("negativePrompts","requiredPrompts")) +
                             int(r["extraAfter"])-int(r["extraBefore"]),
                             int(delta.get("added",0))-int(delta.get("removed",0)))

    def test_guard_failure_preserved(self):
        screen = rows(HERE/"safety-screen.csv")
        self.assertEqual(len(screen),45)
        self.assertEqual(len({(r["split"],r["group"],r["mode"]) for r in screen}),45)
        for group, n, correct, wrong in [("test",6805,14,3),("validation",745,7,0),("piper",180,0,1)]:
            data = [r for r in screen if r["split"]==group]
            self.assertEqual([sum(int(r[k]) for r in data) for k in ("n","pairedCorrect","pairedWrong")],
                             [n, correct, wrong])


if __name__ == "__main__":
    unittest.main()
