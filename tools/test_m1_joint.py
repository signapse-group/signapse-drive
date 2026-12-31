"""Audit the published M1 paired study without private Lab material."""
import csv
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "emulator"


def rows(part):
    with (ROOT/f"M1-joint-{part}.csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def totals(data, keys):
    return [sum(int(r[k]) for r in data) for k in keys.split()]


class JointReports(unittest.TestCase):
    def test_references(self):
        android = rows("android")
        self.assertEqual(len({r["batch"] for r in android}), 66)
        self.assertEqual(totals(android, "count commands correct slots slotsCorrect expired wrong falseActions falseWake"),
                         [4959, 1304, 628, 228, 70, 0, 0, 0, 0])
        detail = rows("files")+rows("prefix")
        self.assertEqual(len(detail), 215)
        self.assertEqual(len({r["apk"] for r in android+detail+rows("diff")+rows("stream")+rows("room")}), 1)
        self.assertEqual(totals(detail, "cases eligible before v3 after gained lost gainedVsV3 lostVsV3"),
                         [4959, 1269, 535, 609, 628, 93, 0, 19, 0])
        self.assertEqual(totals(detail, "extraAfter negativePrompts requiredPrompts wrongSlot bypass"), [64, 62, 8, 0, 0])
        def key(row):
            return row["fixture"], row["group"]
        for label, count in [("L", 14), ("R", 15)]:
            part = [r for r in rows("diff") if r["reference"] == label]
            self.assertEqual(len(set(map(key, part))), 215)
            self.assertEqual(sum(r["status"] == "WARN" for r in part), count)
            self.assertFalse(any(r["status"] == "BLOCK" for r in part))
            if label == "R":
                self.assertEqual({key(r) for r in part if r["status"] == "WARN"},
                                 {key(r) for r in rows("prompts") if r["status"] == "WARN"})
        self.assertEqual(totals(rows("room"), "cases exactConfirm actions"), [179,82,0])

    def test_streams(self):
        rejected = rows("w2-rejected")
        self.assertEqual(totals(rejected, "false"), [1])
        pc, android = rows("pc"), rows("stream")
        for data in pc, android:
            self.assertEqual(len(data), len({r["block"] for r in data}))
            self.assertEqual(totals(data, "false"), [0])
            self.assertEqual({r["block"] for r in data if r["block"].startswith("negative")},
                             {f"negative{i:02}" for i in range(16)})
        self.assertEqual({r["block"]:r["inputSha"] for r in pc},
                         {r["block"]:r["inputSha"] for r in android})
        neg = [r for r in android if r["block"].startswith("negative")]
        self.assertEqual(totals(neg, "streamSeconds verified"), [28800, 0])
        self.assertEqual(totals(android, "playbackHits"), [0])
        self.assertEqual({r["block"]:int(r["hits"]) for r in android if r["block"].startswith("human")},
                         dict(human=30, humannoise=25, humanother=0, humanothernoise=0))


if __name__ == "__main__":
    unittest.main()
