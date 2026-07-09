from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model_prep"))

from aura_model_prep.config import ASSETS, MODEL_ASSETS, ensure_asset_dirs
from aura_model_prep.manifest import manifest_entry, update_manifest
from aura_model_prep.tflite_compat import tflite


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Quantize Whisper Tiny SavedModel to INT8 TFLite.")
    parser.add_argument("--saved-model", type=Path, required=True, help="Whisper Tiny TensorFlow SavedModel directory.")
    parser.add_argument("--allow-select-tf-ops", action="store_true", help="Allow Select TF ops if the graph needs them.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    saved_model = args.saved_model.expanduser().resolve()
    if not saved_model.is_dir():
        raise FileNotFoundError(f"SavedModel directory not found: {saved_model}")
    ensure_asset_dirs()

    converter = tflite.TFLiteConverter.from_saved_model(str(saved_model))
    converter.optimizations = [tflite.Optimize.DEFAULT]
    if args.allow_select_tf_ops:
        converter.target_spec.supported_ops = [
            tflite.OpsSet.TFLITE_BUILTINS,
            tflite.OpsSet.SELECT_TF_OPS,
        ]

    output_path = MODEL_ASSETS / ASSETS.whisper
    output_path.write_bytes(converter.convert())
    update_manifest(manifest_entry("whisper_speech", output_path, "Whisper Tiny INT8 TFLite speech model"))
    print(f"Exported {output_path}")


if __name__ == "__main__":
    main()
