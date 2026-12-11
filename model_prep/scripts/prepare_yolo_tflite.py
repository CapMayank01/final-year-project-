from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ultralytics import YOLO

from aura_model_prep.config import ANDROID_ASSETS, ASSETS, MODEL_ASSETS, ensure_asset_dirs
from aura_model_prep.io import require_file
from aura_model_prep.manifest import manifest_entry, update_manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export YOLOv10n INT8 TFLite for Aura Machina.")
    parser.add_argument("--weights", type=Path, required=True, help="Trained YOLOv10n .pt weights.")
    parser.add_argument("--calibration-data", type=Path, required=True, help="Ultralytics dataset YAML for INT8 calibration.")
    parser.add_argument("--image-size", type=int, default=640)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    weights = require_file(args.weights, "YOLO weights")
    calibration = require_file(args.calibration_data, "YOLO calibration dataset YAML")
    ensure_asset_dirs()

    model = YOLO(str(weights))
    exported = Path(
        model.export(
            format="tflite",
            int8=True,
            imgsz=args.image_size,
            data=str(calibration),
            nms=True,
        )
    )
    exported = require_file(exported, "Exported YOLO TFLite model")
    target = MODEL_ASSETS / ASSETS.yolo
    shutil.copy2(exported, target)
    update_manifest(manifest_entry("yolo_vision", target, "YOLOv10n INT8 TFLite component detector"))
    print(f"Exported {target}")
    labels_path = ANDROID_ASSETS / "labels" / "coco_labels.txt"
    labels = [line.strip() for line in labels_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"Classes ({len(labels)}): {', '.join(labels)}")


if __name__ == "__main__":
    main()
