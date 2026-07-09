from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import tensorflow as tf

from aura_model_prep.config import ASSETS, MODEL_ASSETS, ensure_asset_dirs
from aura_model_prep.io import require_file
from aura_model_prep.manifest import manifest_entry, update_manifest
from aura_model_prep.tflite_compat import tflite


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Quantize MiniLM-L6-v2 SavedModel to INT8 TFLite.")
    parser.add_argument("--saved-model", type=Path, required=True, help="TensorFlow SavedModel directory.")
    parser.add_argument("--representative-txt", type=Path, required=True, help="Calibration text file.")
    return parser.parse_args()


def representative_dataset(path: Path):
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained("sentence-transformers/all-MiniLM-L6-v2")
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        raise ValueError("Representative text file must contain at least one line.")

    def generator():
        for line in lines[:512]:
            inputs = tokenizer(
                line,
                padding="max_length",
                max_length=128,
                truncation=True,
                return_tensors="np"
            )
            # Yield inputs matching the SavedModel input structure (typically just input_ids)
            yield [inputs["input_ids"].astype(np.int32)]

    return generator


def main() -> None:
    args = parse_args()
    saved_model = args.saved_model.expanduser().resolve()
    if not saved_model.is_dir():
        raise FileNotFoundError(f"SavedModel directory not found: {saved_model}")
    representative_txt = require_file(args.representative_txt, "MiniLM representative text")
    ensure_asset_dirs()

    converter = tflite.TFLiteConverter.from_saved_model(str(saved_model))
    converter.optimizations = [tflite.Optimize.DEFAULT]
    converter.representative_dataset = representative_dataset(representative_txt)
    converter.target_spec.supported_ops = [tflite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int32
    converter.inference_output_type = tf.float32

    output_path = MODEL_ASSETS / ASSETS.embedding
    output_path.write_bytes(converter.convert())
    update_manifest(manifest_entry("minilm_embedding", output_path, "MiniLM-L6-v2 INT8 TFLite text embedding model"))
    print(f"Exported {output_path}")


if __name__ == "__main__":
    main()
