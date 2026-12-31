"""Audit published V6 totals without importing private Lab sources."""
import csv
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    with (ROOT/name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def trial(tag):
    return read(f"emulator/M1-v6-{tag}.csv")


def sums(rows, keys):
    return [sum(int(r[k]) for r in rows) for k in keys.split()]


class V6(unittest.TestCase):
    def test_inputs(self):
        full = trial("android")
        self.assertEqual(len({r["batch"] for r in full}),66)
        self.assertEqual({r["model"] for r in full},{"vi-r4-opt"})
        self.assertEqual(len({r["apk"] for r in full+trial("stream")+trial("audit")+trial("room")}),1)
        self.assertEqual(sums(full,"count commands correct wrong falseActions falseWake expired slots slotsCorrect"),
                         [4959,1304,669,0,0,0,0,228,70])
        reports={r["reportSha"] for r in full}
        self.assertTrue(all(r["onnx_reportSha"] in reports and r["ort_reportSha"] not in reports
                            for r in trial("cold")))
        self.assertEqual(sums(trial("room"),"cases actions expired"),[712,0,0])

    def test_warnings(self):
        rows = trial("audit")
        self.assertEqual(len({(r["fixture"],r["group"]) for r in rows}),215)
        a,b=[{(r["fixture"],r["group"]) for r in rows if r[k]=="WARN"} for k in ("v5Status","status")]
        self.assertEqual([len(a),len(a-b),len(b-a),len(b)],[16,5,2,13])
        self.assertEqual(sums(rows,"before after gained lost checked supported applied appliedWrong extra negative"),
                         [661,669,8,0,6,3,3,0,63,62])
        self.assertEqual({(r["fixture"],r["group"]) for r in rows if int(r["restored"])},
                         {("noise","navigation"),("pairs","play")})
        self.assertEqual(sums(rows,"oldLoss restored stillHeld"),[2,2,0])
        self.assertFalse(any(r["status"]=="BLOCK" for r in trial("diff")))

    def test_wake(self):
        streams=trial("stream")
        previous={r["block"]:r for r in read("emulator/M1-v5-stream.csv")}
        self.assertEqual(len(streams),30)
        self.assertEqual({r["block"]:r["inputSha"] for r in streams},
                         {k:r["inputSha"] for k,r in previous.items()})
        self.assertEqual(sums(streams,"false playbackHits"),[0,0])
        self.assertEqual(sums([r for r in streams if r["block"].startswith("negative")],
                              "streamSeconds loads slowCalls"),[28800,157,0])
        self.assertEqual({r["block"]:int(r["hits"]) for r in streams if r["block"] in ("human","humannoise","self")},
                         {"human":33,"humannoise":25,"self":48})

    def test_read_speech(self):
        rows=read("tools/m1_data/fosd-summary.csv")
        self.assertEqual(len({(r["model"],r["mode"]) for r in rows}),12)
        self.assertEqual(len({r["manifest"] for r in rows}),1)
        for r in rows:
            self.assertEqual(sums([r],"cases words musicError"),[37,410,0])
            self.assertEqual(sums([r],"errors exact"),[14,27] if r["mode"]=="clean" else [22,23])


if __name__=="__main__":
    unittest.main()
