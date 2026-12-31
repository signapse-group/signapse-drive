"""Validate both Android runs of the TCAR experiment against the frozen mixtures."""
from pathlib import Path
import csv
import sys
from tcar_v8 import digest,TCAR,START,REPO


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def compare(lab,studies,car="tcar"):
    filename,pin={"tcar":("tcar.wav",TCAR),"start":("car-start.ogg",START)}[car]
    pins=read(REPO/f"tools/m1_wake/{car}-v8.csv")
    if len(pins)!=4 or {(r["block"],r["snr"]) for r in pins}!={(k,d) for k in ("human","humanother") for d in ("0","10")}:
        raise ValueError("Incomplete fixtures")
    source=lab/"research-data-v8"
    if digest(source/filename)!=pin:
        raise ValueError("Different channel")
    for study in studies:
        folder=lab/"research-joint"/study
        apk=digest(folder/"snapshot/app/build/outputs/apk/emulator/app-emulator.apk")
        encoder=digest(folder/"snapshot/weights/wake.ort")
        for p in pins:
            key=p["block"]
            sub=car+"-"+p["snr"]
            name=key+".zip"
            if (digest(lab/"stream"/name)!=p["original"] or p["noise"]!=pin or
                    digest(source/sub/"stream"/name)!=p["inputSha"]):
                raise ValueError("Changed input")
            row,=read(folder/sub/(key+".csv"))
            expected=56 if key=="human" else 0
            hits=int(row["matchedSlots"])
            if (row["block"]!=key or row["inputSha"].lower()!=p["inputSha"] or row["apk"].lower()!=apk
                    or row["abi"]!="x86_64" or row["sdk"]!="33" or row["model"]!="vi-opt"
                    or row["streamSeconds"]!="640" or row["keepSeconds"]!="5" or row["loads"]!=row["binds"]
                    or row["expectedSlots"]!=str(expected) or not 0<=hits<=expected or row.get("traceSamples")
                    or any(row[k]!="1" for k in ("onsetCheck","bandCheck","backgroundProbe","mapped","arenaDisabled"))):
                raise ValueError("Different replay")
            yield dict(study=study,snr=p["snr"],expected=expected,hits=hits,
                       false=int(row["verified"])-hits+int(row["playbackHits"]),
                       encoderSha=encoder,**row)


if __name__=="__main__":
    args=sys.argv[2:]
    car="start" if args[-1]=="--start" else "tcar"
    rows=list(compare(Path(sys.argv[1]),args[:-1] if car=="start" else args,car))
    writer=csv.DictWriter(sys.stdout,list(dict.fromkeys(k for row in rows for k in row)),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["false"] for r in rows):
        sys.exit("Unexpected wake")
