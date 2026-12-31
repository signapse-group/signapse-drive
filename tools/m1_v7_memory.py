"""Summarize the development memory experiments separately from the final streams."""
from pathlib import Path
import csv
import sys
from m1_stream_joint import collect


def compare(lab):
    for study in ("v7map","v7bg","v7external","v7seal","v7trim"):
        folder = lab/"research-joint"/study
        rows = [r for r in collect(folder,lab,True) if r["block"] in ("humandev","humandevnoise")]
        if not any(r["block"]=="humandevnoise" for r in rows):
            raise ValueError(study)
        for row in rows:
            yield dict(study=study, **{k:row.get(k,"") for k in (
                "block expected hits false standbyKiB loadedPss activeMaxKiB pssKiB traceActiveKiB "
                "traceSamples traceGapMs peakKiB over180 binds reclaims reclaimGapMs delayedChecks "
                "inputSha apk encoderSha dataSha").split()})


if __name__=="__main__":
    rows=list(compare(Path(sys.argv[1])))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
