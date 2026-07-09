from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aura_model_prep.config import ANDROID_ASSETS, ASSETS, KNOWLEDGE_ASSETS, MODEL_ASSETS
from aura_model_prep.io import read_json, sha256_file


REQUIRED = {
    "yolo_vision": MODEL_ASSETS / ASSETS.yolo,
    "whisper_speech": MODEL_ASSETS / ASSETS.whisper,
    "minilm_embedding": MODEL_ASSETS / ASSETS.embedding,
    "gemma_llm": MODEL_ASSETS / ASSETS.gemma,
    "rag_knowledge_base": KNOWLEDGE_ASSETS / ASSETS.knowledge_base,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Android AI assets and model_manifest.json.")
    parser.add_argument("--allow-missing", action="store_true", help="Print missing assets without failing.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest_path = ANDROID_ASSETS / ASSETS.manifest
    if not manifest_path.exists():
        if args.allow_missing:
            print(f"Missing manifest: {manifest_path}")
            return
        raise FileNotFoundError(f"Missing manifest: {manifest_path}")

    manifest = read_json(manifest_path)
    entries = {item["name"]: item for item in manifest.get("assets", [])}
    missing = []
    for name, path in REQUIRED.items():
        entry = entries.get(name)
        if not path.exists():
            missing.append(f"{name}: missing file {path}")
            continue
        if entry is None:
            missing.append(f"{name}: missing manifest entry")
            continue
        relative = path.relative_to(ANDROID_ASSETS).as_posix()
        if entry["path"] != relative:
            missing.append(f"{name}: manifest path {entry['path']} != {relative}")
        if entry["sha256"] != sha256_file(path):
            missing.append(f"{name}: sha256 mismatch")

    if missing:
        for issue in missing:
            print(issue)
        if not args.allow_missing:
            raise SystemExit(1)
    else:
        print("All Android AI assets are present and match the manifest.")


if __name__ == "__main__":
    main()
