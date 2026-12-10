from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ANDROID_ASSETS = ROOT / "android_app" / "app" / "src" / "main" / "assets"
MODEL_ASSETS = ANDROID_ASSETS / "models"
KNOWLEDGE_ASSETS = ANDROID_ASSETS / "knowledge_base"


@dataclass(frozen=True)
class AssetNames:
    yolo: str = "yolov10n_int8.tflite"
    whisper: str = "whisper_tiny_int8.tflite"
    embedding: str = "minilm_l6_v2_int8.tflite"
    gemma: str = "gemma_3_1b_int4.task"
    knowledge_base: str = "knowledge_base.bin"
    manifest: str = "model_manifest.json"


ASSETS = AssetNames()


def ensure_asset_dirs() -> None:
    MODEL_ASSETS.mkdir(parents=True, exist_ok=True)
    KNOWLEDGE_ASSETS.mkdir(parents=True, exist_ok=True)
