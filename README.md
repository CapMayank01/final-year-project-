# Aura Machina

On-device multimodal diagnostic assistant for Android.

## Project Layout

```text
AuraMachina/
  android_app/       Android Kotlin MVVM application
  model_prep/        Vision, embedding, and LLM conversion scripts
  llm_rag/           RAG chunking, embedding, and retrieval tooling
  audio_model/       Whisper Tiny conversion and validation assets
  knowledge_base/    Source maintenance knowledge
  benchmarks/        Runtime benchmark plans and generated reports
  docs/              Architecture, roadmap, testing, and debugging docs
  paper/             Final-year paper assets
```

## Current Phase

Phase 1 scaffold is created:

- Gradle project and Android app module
- Clean Architecture package boundaries
- Hilt dependency graph
- CameraX presentation shell
- TensorFlow Lite module interfaces and bootstrap implementations
- RAG retrieval contract and cosine search implementation
- Prompt fusion implementation
- Benchmark, testing, and roadmap documentation

Phase 2 model preparation tooling is created:

- YOLOv10n INT8 TFLite export script
- Whisper Tiny INT8 TFLite conversion script
- MiniLM-L6-v2 INT8 TFLite conversion script
- Gemma 2B INT4 task staging script
- Binary RAG knowledge-base builder
- Android asset manifest validator

## Open in Android Studio

Open the `AuraMachina` folder, allow Gradle sync, then add model assets under:

```text
android_app/app/src/main/assets/models/
android_app/app/src/main/assets/knowledge_base/
```

See `docs/MODEL_PREPARATION.md` for the Phase 2 commands.
