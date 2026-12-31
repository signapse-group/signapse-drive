"""Locate unmatched wake proposals in aggregate. Slot marks are read only after replay."""
import csv
from pathlib import Path
import sys
import tempfile
import zipfile
from unittest.mock import patch as override
import context_pc as pc
from stage_rumble import filtered


def report(root,blocks):
    with tempfile.TemporaryDirectory(dir=root/"research-memory-v8") as tmp:
        folder=Path(tmp)
        original=pc.extend
        def instrument(body,trial):
            src=filtered(original(body)).replace('File(file.parentFile, "temporal.f32")', 'File(file.parentFile.parentFile.parentFile.parentFile, "research-wake-v2/consensus.f32")')
            src=src.replace("var lastWake =", "val events = mutableListOf<String>()\n    var lastWake =")
            for tag,pos in (("C","cnn"),("O","start")):
                src=src.replace("lastWake = "+pos,'events.add("'+tag+'$'+pos+'-$tick")\n                    lastWake = '+pos)
            return src.replace('" rumbleSamples=', '" events=$'+'{events.joinToString(",")} rumbleSamples=')
        with override.object(pc,"extend",instrument):
            cmd=pc.compile_pair(folder)
        rec=pc.recognizer(root)
        for block in blocks:
            path=root/"stream"/(block+".zip")
            if not path.resolve().is_relative_to(root/"research-data-v8"):
                raise ValueError("Expected external mixture")
            row,_=pc.replay(cmd,root,block,rec,True,{})
            with zipfile.ZipFile(path) as z:
                marks=z.read("slots.bin")
            events=[(x[0],*map(int,x[1:].split("-"))) for x in row["events"].split(",") if x]
            if len(events)!=int(row["verified"]):
                raise ValueError("Missing event")
            counts=dict.fromkeys(["earlyC","earlyO","otherC","otherO","overlap","confirmedLater"],0)
            for kind,start,end in events:
                if not marks[start//400]:
                    early=end//400<len(marks) and marks[end//400]
                    counts[("early" if early else "other")+kind]+=1
                    counts["overlap"]+=int(any(0<start-i<400 for _,i,_ in events))
                    counts["confirmedLater"]+=int(any(0<i-start<400 for _,i,_ in events))
            yield dict(source=path.parent.parent.name,block=path.stem,total=len(events),**counts,inputSha=pc.digest(path))


if __name__=="__main__":
    pc.desktop.LOW=pc.subprocess.IDLE_PRIORITY_CLASS
    rows=list(report(Path(sys.argv[1]).resolve(),sys.argv[2:]))
    w=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
