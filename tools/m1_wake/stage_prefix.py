"""Install the two-piece adaptation only into ONSET in an isolated Lab snapshot."""
import argparse
import hashlib
from pathlib import Path
from stage_hybrid import REPO,SOURCE
from stage_aligned import replace

PIN="e2413995a410476e71644460e9886ca012c55304fdac222908815e9c0fe0a60e"


def stage(root,lab):
    root=root.resolve()
    lab=lab.resolve()
    if root.is_relative_to(REPO) or lab.is_relative_to(REPO) or root.name!="snapshot":
        raise ValueError("Private Lab snapshot required")
    files=[root/SOURCE/"Benchmark.kt",root/"tools/emulator-test.ps1"]
    weights=root/"weights"/"wake-joiner.onnx"
    if weights.parent.resolve()!=weights.parent or any(f.resolve()!=f or f.stat().st_nlink!=1 for f in files):
        raise ValueError("Use independent files")
    raw=(lab/"research-wake-v8/joiner-epoch-12-avg-8.int8.onnx").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:
        raise ValueError("Changed prefix joiner")
    bench,runner=[f.read_text(encoding="utf8") for f in files]
    bench=replace(bench,'when (name) {','when (name) {\n                "wake-joiner.onnx" -> require(hex == "'+PIN+'")')
    bench=replace(bench,'val joiner = when {','val joiner = when {\n            model == "vi-opt" && profile == Profile.ONSET -> "wake-joiner.onnx"')
    runner=replace(runner,'$hash, $name = $pin -split \'  \'',"""$hash, $name = $pin -split '  '
        if ($OnsetCheck -and $Optimized -and !$Cabin -and !$Online -and $name -eq 'joiner-epoch-12-avg-8.int8.onnx') {
            Get-Item -LiteralPath "$repo/weights/wake-joiner.onnx"
            continue
        }""")
    with weights.open("xb") as out:
        out.write(raw)
    for path,data in zip(files,[bench,runner]):
        path.write_text(data,encoding="utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("snapshot",type=Path)
    cli.add_argument("lab",type=Path)
    args=cli.parse_args()
    stage(args.snapshot,args.lab)
