from __future__ import annotations

import argparse
import struct
from pathlib import Path


MAGIC = b"AMKB1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Aura Machina knowledge_base.bin.")
    parser.add_argument("--file", type=Path, required=True)
    return parser.parse_args()


def read_string(handle) -> str:
    raw_size = handle.read(4)
    if len(raw_size) != 4:
        raise ValueError("Unexpected end of file while reading string size.")
    size = struct.unpack("<I", raw_size)[0]
    payload = handle.read(size)
    if len(payload) != size:
        raise ValueError("Unexpected end of file while reading string payload.")
    return payload.decode("utf-8")


def main() -> None:
    args = parse_args()
    with args.file.open("rb") as handle:
        magic = handle.read(5)
        if magic != MAGIC:
            raise ValueError(f"Invalid magic header: {magic!r}")
        count, dimension = struct.unpack("<II", handle.read(8))
        if dimension != 384:
            raise ValueError(f"Expected 384-dimensional embeddings, got {dimension}.")
        for _ in range(count):
            read_string(handle)
            read_string(handle)
            read_string(handle)
            read_string(handle)
            embedding = handle.read(4 * dimension)
            if len(embedding) != 4 * dimension:
                raise ValueError("Unexpected end of file while reading embedding.")
        remaining = handle.read(1)
        if remaining:
            raise ValueError("Trailing bytes found after final knowledge chunk.")
    print(f"Valid knowledge base: chunks={count}, dimension={dimension}")


if __name__ == "__main__":
    main()
