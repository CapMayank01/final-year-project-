# Phase 2: Model Preparation

## Architecture

Model preparation is separated from the Android runtime:

- `model_prep/` converts and validates computer-vision, embedding, and LLM assets.
- `audio_model/` converts Whisper Tiny for offline speech recognition.
- `llm_rag/` builds the binary knowledge base consumed by Android.
- `android_app/app/src/main/assets/` stores only finalized runtime assets.

Android reads these files through `ModelConfig.kt`:

```text
models/yolov10n_int8.tflite
models/whisper_tiny_int8.tflite
models/minilm_l6_v2_int8.tflite
models/gemma_3_1b_int4.task
knowledge_base/knowledge_base.bin
model_manifest.json
```

## Files Created

- `model_prep/requirements.txt`
- `model_prep/aura_model_prep/config.py`
- `model_prep/aura_model_prep/io.py`
- `model_prep/aura_model_prep/manifest.py`
- `model_prep/scripts/prepare_yolo_tflite.py`
- `model_prep/scripts/prepare_minilm_tflite.py`
- `model_prep/scripts/prepare_gemma_task.py`
- `model_prep/scripts/validate_android_assets.py`
- `audio_model/prepare_whisper_tflite.py`
- `llm_rag/build_knowledge_base.py`
- `llm_rag/validate_knowledge_base.py`
- `model_prep/calibration/representative_text.txt`
- `model_prep/calibration/yolo_dataset.example.yaml`

## Environment Setup

```powershell
cd AuraMachina
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r model_prep\requirements.txt
```

## Conversion Commands

YOLOv10n INT8 TFLite:

```powershell
python model_prep\scripts\prepare_yolo_tflite.py `
  --weights C:\models\aura_yolov10n.pt `
  --calibration-data model_prep\calibration\yolo_dataset.example.yaml `
  --image-size 640
```

MiniLM-L6-v2 INT8 TFLite:

```powershell
python model_prep\scripts\prepare_minilm_tflite.py `
  --saved-model C:\models\minilm_saved_model `
  --representative-txt model_prep\calibration\representative_text.txt
```

Whisper Tiny INT8 TFLite:

```powershell
python audio_model\prepare_whisper_tflite.py `
  --saved-model C:\models\whisper_tiny_saved_model
```

Gemma 2B INT4 MediaPipe task:

```powershell
python model_prep\scripts\prepare_gemma_task.py `
  --task-file C:\models\gemma_2b_int4.task
```

RAG knowledge base:

```powershell
python llm_rag\build_knowledge_base.py `
  --chunks knowledge_base\maintenance_chunks.json
```

Validate all Android assets:

```powershell
python model_prep\scripts\validate_android_assets.py
python llm_rag\validate_knowledge_base.py `
  --file android_app\app\src\main\assets\knowledge_base\knowledge_base.bin
```

## Integration

Each preparation script writes directly to the Android asset location and updates `model_manifest.json` with:

- asset name
- relative Android asset path
- SHA-256 checksum
- byte size
- description

The Android runtime uses this structure:

- `TfliteVisionModule` loads YOLO from `models/yolov10n_int8.tflite`.
- `TfliteWhisperModule` loads Whisper from `models/whisper_tiny_int8.tflite`.
- `TfliteEmbeddingModule` loads MiniLM from `models/minilm_l6_v2_int8.tflite`.
- `BinaryKnowledgeBase` reads `knowledge_base/knowledge_base.bin`.
- `MediaPipeLlmEngine` stages `models/gemma_3_1b_int4.task` into app internal storage.

## Testing Procedure

1. Create the Python 3.10 environment.
2. Install `model_prep/requirements.txt`.
3. Run each preparation script with real source model files.
4. Run `validate_android_assets.py`.
5. Open Android Studio and sync Gradle.
6. Build `:android_app:app:assembleDebug`.
7. Install on device and confirm all model initialization steps complete.

## Debugging Checklist

- If imports fail, confirm the virtual environment is active.
- If YOLO export fails, confirm the dataset YAML points to real calibration images.
- If MiniLM conversion fails, verify the SavedModel accepts an `int32` token tensor.
- If Whisper conversion fails, retry with `--allow-select-tf-ops` and inspect APK size.
- If RAG build downloads slowly, pre-cache `sentence-transformers/all-MiniLM-L6-v2`.
- If Android throws `FileNotFoundException`, compare asset paths against `ModelConfig.kt`.
- If checksum validation fails, rerun the preparation script that owns the asset.
