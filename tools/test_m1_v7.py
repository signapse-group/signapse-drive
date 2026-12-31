"""Verify the V7 reports with only anonymous checked-in aggregates."""
import unittest
from test_m1_v6 import read, sums


def trial(part):
    return read(f"emulator/M1-v7-{part}.csv")


class V7(unittest.TestCase):
    def test_matrix(self):
        full = trial("android")
        self.assertEqual(len({r["batch"] for r in full}), 66)
        self.assertEqual({r["apk"] for part in ("android","stream","trace","audit","room")
                          for r in trial(part)},
                         {"A5F35EDCDA8BA65019A44E48E8C01EAC518D054C8640A8B9655D11843794C968"})
        self.assertEqual(sums(full,"count commands correct wrong falseActions falseWake expired slots slotsCorrect"),
                         [4959,1304,670,0,0,0,0,228,70])
        self.assertEqual(sums(trial("room"),"cases actions expired"),[712,0,0])
        self.assertFalse(any(r["status"]=="BLOCK" for r in trial("diff")))
        rows = trial("audit")
        self.assertEqual(len({(r["fixture"],r["group"]) for r in rows}),215)
        a,b=[{(r["fixture"],r["group"]) for r in rows if r[k]=="WARN"} for k in ("v6Status","status")]
        self.assertEqual((len(a),a-b,b-a,len(b)),(13,{("vkyc-unseen1","stop")},set(),12))
        self.assertEqual(sums(rows,"before after gained lost checked supported applied appliedWrong extra negative"),
                         [669,670,1,0,2,1,1,0,62,62])
        self.assertEqual(sums([r for r in trial("prompts") if r["status"]=="WARN"],"added disagree acousticVeto"),
                         [16,8,7])

    def test_streams(self):
        streams = trial("stream")
        old = read("emulator/M1-v6-stream.csv")
        self.assertEqual(len(streams),30)
        self.assertEqual({r["block"]:r["inputSha"] for r in streams},{r["block"]:r["inputSha"] for r in old})
        self.assertEqual(sums([r for r in streams if r["block"].startswith("negative")],
                              "streamSeconds loads cpuMs"),[28800,157,801406])
        self.assertEqual({r["block"]:int(r["hits"]) for r in streams if r["block"] in ("human","humannoise","self")},
                         {"human":32,"humannoise":26,"self":49})
        traced = {r["block"]:r for r in trial("trace")}
        self.assertEqual(set(traced),{r["block"] for r in streams}|{"humandev","humandevnoise"})
        self.assertEqual(sum(int(r["traceSamples"]) for r in traced.values()),54415)
        self.assertEqual(max(int(r["peakKiB"]) for r in traced.values()),168527)
        for row in streams:
            other=traced[row["block"]]
            for key in ("inputSha","hits","loads","verified","delayedChecks","false","playbackHits"):
                self.assertEqual(row[key],other[key],(row["block"],key))
        for row in streams+list(traced.values()):
            self.assertEqual(sums([row],"false playbackHits"),[0,0])
            self.assertEqual(row["binds"],row["loads"])
            self.assertEqual(row["encoderSha"],"a6c4b82b4ce2367ad47d3a3988089cbef7a3e6c7e45d8fd53c03a9b690e98259")
            self.assertEqual(int(row["over180"]),0)
            self.assertLessEqual(int(row["peakKiB"]),180*1024)
            self.assertLessEqual(int(row["pssKiB"]),150*1024)

    def test_speech(self):
        for source,n,words,results in (("fosd",22,320,[(23,13),(23,12)]),
                                        ("fleurs",30,1167,[(140,8),(142,5)])):
            rows=read(f"tools/m1_data/{source}-V6.csv")
            self.assertEqual(len({r["inputSha"] for r in rows}),1)
            for mode,(errors,exact) in zip(("clean","noise10"),results):
                self.assertEqual(sums([r for r in rows if r["mode"]==mode],"cases words errors exact musicError"),
                                 [n,words,errors,exact,0])


if __name__=="__main__":
    unittest.main()
