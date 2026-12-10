# Aura Machina Architecture

## Architectural Decisions

Aura Machina uses Clean Architecture with MVVM on Android:

- Presentation owns `MainActivity`, `AuraViewModel`, `AuraUiState`, `AuraCameraManager`, and `OverlayView`.
- Domain owns model types and module contracts.
- Data owns TensorFlow Lite, MediaPipe, audio, RAG, and prompt fusion implementations.

Dependency injection is handled by Hilt. Long-running model work uses coroutines and Flow to avoid blocking the UI thread.

## Dependency Graph

```text
MainActivity
  -> AuraViewModel
      -> VisionModule
      -> EmbeddingModule
      -> KnowledgeBase
      -> MultimodalFusion
      -> LlmEngine

AuraCameraManager
  -> CameraX Preview + ImageAnalysis
  -> VisualContext callback

TfliteVisionModule
  -> YOLOv10n INT8 TFLite
  -> NNAPI, GPU, CPU fallback path

AndroidAudioProcessor
  -> 16kHz mono PCM capture
  -> noise gate

TfliteWhisperModule
  -> Whisper Tiny INT8 TFLite

TfliteEmbeddingModule
  -> MiniLM-L6-v2 INT8 TFLite

BinaryKnowledgeBase
  -> knowledge_base.bin
  -> cosine similarity Top-K retrieval

DefaultMultimodalFusion
  -> Visual context + retrieved chunks + question

MediaPipeLlmEngine
  -> Gemma 2B INT4 task
  -> streaming token Flow
```

## Android Assets

Expected runtime assets:

```text
android_app/app/src/main/assets/models/yolov10n_int8.tflite
android_app/app/src/main/assets/models/whisper_tiny_int8.tflite
android_app/app/src/main/assets/models/minilm_l6_v2_int8.tflite
android_app/app/src/main/assets/models/gemma_3_1b_int4.task
android_app/app/src/main/assets/knowledge_base/knowledge_base.bin
android_app/app/src/main/assets/model_manifest.json
```

Phase 2 preparation details are documented in `docs/MODEL_PREPARATION.md`.
