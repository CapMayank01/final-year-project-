from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model_prep"))

from sentence_transformers import SentenceTransformer
import numpy as np

from aura_model_prep.config import ASSETS, KNOWLEDGE_ASSETS, ensure_asset_dirs
from aura_model_prep.io import require_file
from aura_model_prep.manifest import manifest_entry, update_manifest


MAGIC = b"AMKB1"
EMBEDDING_DIM = 384


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Aura Machina binary RAG knowledge base.")
    parser.add_argument("--chunks", type=Path, default=Path("knowledge_base/maintenance_chunks.json"))
    parser.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    return parser.parse_args()


def write_string(handle, value: str) -> None:
    encoded = value.encode("utf-8")
    handle.write(struct.pack("<I", len(encoded)))
    handle.write(encoded)


def main() -> None:
    args = parse_args()
    chunks_path = require_file(args.chunks, "Knowledge chunks JSON")
    ensure_asset_dirs()
    chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
    if not isinstance(chunks, list) or not chunks:
        raise ValueError("Knowledge chunks JSON must be a non-empty list.")

    model = SentenceTransformer(args.model)
    texts = [item["text"] for item in chunks]
    embeddings = np.asarray(model.encode(texts, normalize_embeddings=True))
    if embeddings.shape[1] != EMBEDDING_DIM:
        raise ValueError(f"Embedding dimension must be {EMBEDDING_DIM}, got {embeddings.shape[1]}.")

    output_path = KNOWLEDGE_ASSETS / ASSETS.knowledge_base
    with output_path.open("wb") as handle:
        handle.write(MAGIC)
        handle.write(struct.pack("<II", len(chunks), EMBEDDING_DIM))
        for item, embedding in zip(chunks, embeddings):
            write_string(handle, item["id"])
            write_string(handle, item["title"])
            write_string(handle, item["source"])
            write_string(handle, item["text"])
            handle.write(struct.pack(f"<{EMBEDDING_DIM}f", *embedding.tolist()))

    update_manifest(manifest_entry("rag_knowledge_base", output_path, "Binary RAG chunks with 384-dimensional embeddings"))
    print(f"Exported {output_path}")


if __name__ == "__main__":
    main()
