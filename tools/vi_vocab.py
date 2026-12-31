"""Export the pinned Zipformer SentencePiece vocabulary outside the repository."""
import hashlib
from pathlib import Path
import sys

import sentencepiece


def export(lab: Path):
    if lab.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use an external lab directory")
    source = lab / "sherpa-onnx-zipformer-vi-int8-2025-04-20/bpe.model"
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != "289dbb44527c13c419ae3a4d8ce6a349f01a97f8777e69934a77e3692d2f10db":
        raise ValueError("Unexpected BPE model")
    sp = sentencepiece.SentencePieceProcessor(model_proto=data)
    vocab = "".join(f"{sp.id_to_piece(i)} {sp.get_score(i)}\r\n"
                    for i in range(sp.get_piece_size())).encode("utf8")
    if hashlib.sha256(vocab).hexdigest() != "ab5caba0472665f754bd0991c38186bfee9e6bb692b86b9b15f80b7d70865111":
        raise ValueError("Unexpected vocabulary")
    (lab / "vocab.txt").write_bytes(vocab)


if __name__ == "__main__":
    export(Path(sys.argv[1]).resolve())
