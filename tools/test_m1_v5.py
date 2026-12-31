"""Verify the published V5 studies, including failed trials. No private inputs."""
import csv
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "emulator"


def read(part):
    with (ROOT/f"M1-v5-{part}.csv").open(encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def total(rows, names):
    return [sum(int(r[k]) for r in rows) for k in names.split()]


class V5(unittest.TestCase):
    def test_comparison(self):
        android = read("android")
        groups = read("files")+read("prefix")
        self.assertEqual(len({r["batch"] for r in android}),66)
        self.assertEqual(len({r["apk"] for r in groups+android+read("diff")+read("stream")+read("cold")}),1)
        self.assertEqual({r["model"] for r in android},{"vi-r4-ort"})
        self.assertEqual(total(android,"count commands correct wrong falseActions falseWake expired slots slotsCorrect"),
                         [4959,1304,661,0,0,0,0,228,69])
        self.assertEqual(total(groups,"before v4c after gainedVsV4c lostVsV4c extraAfter negativePrompts bypass wrongSlot"),
                         [535,628,661,35,2,64,58,0,0])
        for ref, warns in [("R",16),("L",15)]:
            rows = [r for r in read("diff") if r["reference"]==ref]
            self.assertEqual(len({(r["fixture"],r["group"]) for r in rows}),215)
            self.assertEqual(sum(r["status"]=="WARN" for r in rows),warns)
            self.assertFalse(any(r["status"]=="BLOCK" for r in rows))

    def test_veto_rejected(self):
        rows = read("audit")
        self.assertEqual(total(rows,"vetoPositive vetoNegative gained lost"),[2,4,35,2])
        old, new = [{(r["fixture"],r["group"]) for r in rows if r[k]=="WARN"} for k in ("was","now")]
        self.assertEqual([len(old),len(old-new),len(new-old),len(new)],[15,5,6,16])
        undo = read("rollback")
        self.assertEqual(total(undo,"cases restoredValid restoredNegative unexpected gained lost"),[452,2,4,0,0,0])
        self.assertEqual({r["after"] for r in undo},{r["apk"] for r in read("room")})
        self.assertEqual(total(read("room"),"cases exactConfirm actions"),[179,81,0])

    def test_paired(self):
        pairs = read("cold")
        self.assertEqual(len(pairs),20)
        self.assertEqual(sum(r["first"]=="vi-r4-opt" for r in pairs),10)
        self.assertEqual(total(pairs,"count gained lost changedOutcomes changedErrorCounts"),[1736,0,0,1,20])
        android = {r["reportSha"] for r in read("android")}
        self.assertTrue(all(r["ort_reportSha"] in android and r["onnx_reportSha"] not in android for r in pairs))

    def test_streams(self):
        streams = read("stream")
        by_name = {r["block"]:r for r in streams}
        self.assertEqual(len(streams),len(by_name))
        self.assertEqual(total([by_name[f"negative{i:02}"] for i in range(16)],"streamSeconds loads verified"),
                         [28800,157,0])
        self.assertEqual(total(streams,"false playbackHits"),[0,0])
        self.assertEqual([by_name[k]["hits"] for k in ("human","humannoise","self")],["33","24","48"])


if __name__=="__main__":
    unittest.main()
