"""Published V8 aggregates. No private audio or transcripts required."""
import unittest
from test_m1_v6 import read,sums


def trial(part):
    return read(f"emulator/M1-v8-{part}.csv")


APK="8B8623E766650E481F5A1AAA2C9D430DFBCC8183E40786BC918CF744395517F5"
GRAPH="DA8F4572D2B649E4B858C8DA591069C035E00EDC8AB1D5EDB35A44775ED1958A"
ENCODER="85f40fae38e08e77f8269eb1b5908bc87e8efbcd974e45674cd00d8fe7534a5b"


class V8(unittest.TestCase):
    def test_matrix(self):
        rows=trial("android")
        self.assertEqual(len({r["batch"] for r in rows}),66)
        self.assertEqual({r["apk"] for part in ("android","audit","room","diff")
                          for r in trial(part)},{GRAPH})
        self.assertEqual({r["apk"] for part in ("trace","stream","stable-partial")
                          for r in trial(part)},{APK})
        # The V8stable replay was paused. Never label its 32 batches as 66.
        subset=trial("stable-partial")
        self.assertEqual(len({r["fixture"] for r in subset}),32)
        controls={(r["fixture"],r["group"]):r for r in trial("audit")}
        for row in subset:
            old=controls[(row["fixture"],row["group"])]
            self.assertEqual({k:v for k,v in old.items() if k!="apk"},
                             {k:v for k,v in row.items() if k!="apk"})
        self.assertEqual(sums(rows,"count commands correct wrong falseActions falseWake expired slots slotsCorrect"),
                         [4959,1304,681,0,0,0,0,228,70])
        self.assertEqual(sums(trial("room"),"cases actions expired"),[712,0,0])
        before={r["batch"]:r for r in trial("graph-android")}
        for row in rows:
            old=before[row["batch"]]
            for k in ("inputSha","correct","wrong","falseActions","falseWake","clarify","expired"):
                self.assertEqual(row[k],old[k],(row["batch"],k))

    def test_warnings(self):
        audit=trial("audit")
        self.assertEqual(len({(r["fixture"],r["group"]) for r in audit}),215)
        self.assertEqual(sums(audit,"before after gained lost checked stable supported applied appliedWrong extra negative"),
                         [670,681,11,0,37,11,11,11,0,51,62])
        self.assertFalse(any(r["status"]=="BLOCK" for r in trial("diff")))
        old,new=[{(r["fixture"],r["group"]) for r in audit if r[key]=="WARN"} for key in ("v7Status","status")]
        self.assertEqual((len(old),len(new),new-old),(12,9,set()))
        self.assertEqual(old-new,{("vkyc-"+x,"play") for x in ("musicref","secondnoise1","track1")})
        warning=read("tools/m1_music/warn-v8.csv")
        self.assertEqual({r["apk"] for r in warning},{GRAPH})
        self.assertEqual(sums(warning,"addedAsks addedDisagree addedAcousticVeto addedOther"),[12,8,3,1])

    def test_streams(self):
        streams=trial("stream")
        self.assertEqual(len(streams),30)
        self.assertEqual({r["block"]:r["inputSha"] for r in streams},
                         {r["block"]:r["inputSha"] for r in read("emulator/M1-v7-stream.csv")})
        neg=[r for r in streams if r["block"].startswith("negative")]
        self.assertEqual(sums(neg,"streamSeconds loads cpuMs"),[28800,158,1033366])
        self.assertEqual({r["block"]:int(r["hits"]) for r in streams if r["block"] in ("human","humannoise","self")},
                         {"human":33,"humannoise":26,"self":48})
        trace={r["block"]:r for r in trial("trace")}
        self.assertEqual(len(trace),32)
        self.assertEqual(sums(trace.values(),"traceSamples"),[54643])
        self.assertEqual(max(int(r["peakKiB"]) for r in trace.values()),167993)
        for row in streams:
            for k in ("inputSha","hits","verified","loads","rumbleWindows","rumbleSamples"):
                self.assertEqual(row[k],trace[row["block"]][k],(row["block"],k))
        for row in streams+list(trace.values()):
            self.assertEqual(row["encoderSha"],ENCODER)
            self.assertEqual(row["sustained"],"1")
            self.assertEqual(row["loads"],row["binds"])
            self.assertEqual(sums([row],"false playbackHits over180"),[0,0,0])
            self.assertLessEqual(int(row["peakKiB"]),180*1024)
            self.assertLessEqual(int(row["pssKiB"]),150*1024)

    def test_vehicle_mix(self):
        for mode,hits,fail in (("tcar",[33,34],{"v7trim","v8graph"}),("start",[35,29],{"v8filter"})):
            rows=trial(mode)
            pins={(r["block"],r["snr"]):r for r in read(f"tools/m1_wake/{mode}-v8.csv")}
            self.assertEqual(len({(r["study"],r["block"],r["snr"]) for r in rows}),20)
            self.assertEqual({r["study"] for r in rows if int(r["false"])},fail)
            current=[r for r in rows if r["study"]=="v8stable"]
            self.assertEqual({r["apk"] for r in current},{APK})
            self.assertEqual(sums(current,"expected false playbackHits"),[112,0,0])
            self.assertEqual({r["snr"]:int(r["hits"]) for r in current if r["block"]=="human"},
                             dict(zip(("10","0"),hits)))
            for r in rows:
                self.assertEqual(r["inputSha"].lower(),pins[(r["block"],r["snr"])]["inputSha"])


if __name__=="__main__":
    unittest.main()
