"""Apply the same 3-view rule in reverse to unresolved disagreements, offline only."""
from recovery import sha, words, np, Path, batches, fixture, csv, evidence, sys, TARGETS, yield_to_emulator
from recovery_screen import extra
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'m1_data'))
from fosd import load
import zipfile


def screen(lab):
    folder=lab/"research-joint/v6retry/cold-onnx-BACKGROUND"
    yield_to_emulator()
    asr=load(lab,"V6")
    acoustic=evidence(lab)
    def decode(x,pad):
        yield_to_emulator()
        s=asr.create_stream()
        s.accept_waveform(16000,np.pad(x,(16*pad,0)))
        asr.decode_stream(s)
        return words(s.result.text)
    for name,info,rows in batches([folder]):
        path=fixture(lab,name)
        if info["apk"].lower()!="d700a7e0f4261a3abae6c3b878c3baea58dc6980c106bbe25870e40103c32a35" or sha(path)!=info["inputSha"].lower():
            raise ValueError("Unmatched Android trial")
        stats=dict.fromkeys("disagreements short music checked supported wrong".split(),0)
        with zipfile.ZipFile(path) as archive:
            for i,r in enumerate(rows):
                if r["disagree"]!="true" or r["state"]!="READY":
                    continue
                stats["disagreements"]+=1
                if int(r["durationMs"])>2000:
                    continue
                raw=np.frombuffer(archive.read(f"{i}.wav")[44:],"<i2").astype("f")/32768
                if len(raw)>32000:
                    continue
                stats["short"]+=1
                first=decode(raw,100)
                if first not in TARGETS:
                    continue
                stats["music"]+=1
                cnt,candidate=extra(decode(raw,200),first,raw,decode,acoustic,r["elevatedFloor"]=="true")
                stats["checked"]+=cnt["musicCheck"]
                if candidate is not None:
                    stats["supported"]+=1
                    stats["wrong"]+=int(candidate!=words(archive.read(f"{i}.ref").decode("utf-8-sig")))
        yield dict(fixture=name,**stats)


if __name__=="__main__":
    rows=list(screen(Path(sys.argv[1]).resolve()))
    writer=csv.DictWriter(sys.stdout,rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if any(r["wrong"] for r in rows) or not sum(r["supported"] for r in rows):
        sys.exit("No safe improvement")
