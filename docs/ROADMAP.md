# Aura Machina Implementation Roadmap

## Phase 1: Environment Setup

- Create Android Gradle project.
- Configure Kotlin, CameraX, TensorFlow Lite, MediaPipe, Hilt, Coroutines, Flow, and Gson.
- Add Clean Architecture packages and DI graph.

## Phase 2: Model Preparation

- Export YOLOv10n industrial detector to INT8 TensorFlow Lite.
- Convert Whisper Tiny to INT8 TensorFlow Lite with 16kHz mono input.
- Convert MiniLM-L6-v2 to INT8 TensorFlow Lite with 384-dimensional output.
- Package Gemma 2B INT4 for MediaPipe LLM Inference.
- Generate `knowledge_base.bin` and `model_manifest.json`.
- Validate Android asset checksums before app builds.

## Phase 3: Vision Pipeline

- Connect CameraX frames to YOLO inference.
- Implement RGB conversion, adaptive FPS, post-processing, and overlay drawing.
- Benchmark NNAPI, GPU, and CPU paths.

## Phase 4: RAG System

- Build chunking, embedding, and binary knowledge base generation.
- Implement cosine Top-K retrieval.
- Add retrieval precision checks.

## Phase 5: LLM Integration

- Replace bootstrap LLM adapter with MediaPipe LLM session.
- Add streaming token callbacks.
- Tune prompt budget and TTFT.

## Phase 6: Full Pipeline Integration

- Connect camera, voice, Whisper, embeddings, RAG, fusion, LLM, UI, and TTS.
- Add state recovery and offline error handling.

## Phase 7: Benchmarking

- Add instrumented latency, memory, and battery measurements.
- Export CSV and plots for final project evaluation.

## Phase 8: Research Paper Assets

- Generate architecture diagrams, model comparison tables, ablation results, and screenshots.
