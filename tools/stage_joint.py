"""Enable CNN proposals only in a private Android file replay snapshot."""
from pathlib import Path
import hashlib
import sys


def replace(path, before, after):
    source = path.read_text(encoding="utf-8")
    if source.count(before) != 1:
        raise ValueError(f"Check upstream changes in {path.name}")
    path.write_text(source.replace(before, after), encoding="utf-8")


def stage(folder, pin):
    folder = folder.resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[1]) or folder.name != "snapshot":
        raise ValueError("Use an isolated snapshot")
    weights = folder / "weights/temporal.f32"
    if hashlib.sha256(weights.read_bytes()).hexdigest() != pin.lower():
        raise ValueError("Unexpected temporal weights")
    app = folder / "app/src/main"
    src = app / "java/com/signapse/drive/lab"
    replace(src / "Benchmark.kt", 'val allowed = pins("models.sha256")',
            f'val allowed = listOf("{pin.lower()}  temporal.f32") + pins("models.sha256")')
    replace(src / "Benchmark.kt", 'files.add("wake-prefix.f32")',
            'files.addAll(listOf("wake-prefix.f32", "temporal.f32"))')
    pipeline = src / "Pipeline.kt"
    replace(pipeline, "    private val connected = spectrum", """
    private val cnn = if (usePrefix) HybridWake(File(dir, "temporal.f32")) else null
    // The file route has its own two full-utterance ASR checks, including
    // agreement on the command suffix. Never crop a possible negation.
    fun propose(raw: FloatArray): Boolean {
        val detector = cnn ?: return false
        detector.reset()
        val half = 330 * 160
        val ring = FloatArray(2 * half)
        for (tick in 0 until raw.size / 160) {
            val offset = tick * 160 % half
            raw.copyInto(ring, offset, tick * 160, tick * 160 + 160)
            raw.copyInto(ring, offset + half, tick * 160, tick * 160 + 160)
            if (detector.advance(ring, offset, tick) >= 0) return true
        }
        return false
    }
    private val connected = spectrum""")
    replace(pipeline, "val candidate = matched || onsetCandidate",
            "val candidate = matched || onsetCandidate || wake?.propose(raw) == true")


if __name__ == "__main__":
    stage(Path(sys.argv[1]), sys.argv[2])
