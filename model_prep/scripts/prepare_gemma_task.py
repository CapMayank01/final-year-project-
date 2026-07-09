from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aura_model_prep.config import ASSETS, MODEL_ASSETS, ensure_asset_dirs
from aura_model_prep.io import require_file
from aura_model_prep.manifest import manifest_entry, update_manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Stage a MediaPipe Gemma 2B INT4 .task file for Android.")
    parser.add_argument("--task-file", type=Path, required=True, help="MediaPipe-compatible Gemma 2B INT4 .task bundle.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    task_file = require_file(args.task_file, "Gemma .task file")
    if task_file.suffix != ".task":
        raise ValueError("Gemma model must be a MediaPipe .task bundle.")
    ensure_asset_dirs()
    target = MODEL_ASSETS / ASSETS.gemma
    shutil.copy2(task_file, target)
    update_manifest(manifest_entry("gemma_llm", target, "Gemma 2B INT4 MediaPipe LLM task bundle"))
    print(f"Staged {target}")


if __name__ == "__main__":
    main()
