# Graph Report - AuraMachina  (2026-10-19)

## Corpus Check
- Corpus is ~40,997 words - fits in a single context window. You may not need a graph.

## Summary
- 382 nodes · 767 edges · 26 communities (9 shown, 17 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 10 edges (avg confidence: 0.89)
- Token cost: 1,200 input · 800 output

## Community Hubs (Navigation)
- Model Preparation Tooling & Scripts
- Multimodal Sensor Fusion & Spatial Matching
- Knowledge Base & Vector Search
- MediaPipe LLM Inference Engine
- Hilt Dependency Injection & Config
- Android UI & Main Activity
- CameraX Frame Capture & Control
- TFLite Vision & YOLO Inference
- Audio Processing & Spectrogram Analysis
- PaddleOCR Text Recognition Engine
- Whisper JNI Native Bridge
- System Architecture & Core Docs
- BERT WordPiece Tokenizer
- Whisper Speech-to-Text Module
- Application Entry & Hilt Lifecycle
- Domain Result & Error Types
- Hardware Specs & Performance Budgets
- Engine Audio Diagnostics
- Contribution Guidelines
- Roadmap & Milestones
- Model Prep Pipeline

## God Nodes (most connected - your core abstractions)
1. `AuraViewModel` - 25 edges
2. `ModelConfig` - 17 edges
3. `TfliteVisionModule` - 16 edges
4. `Detection` - 16 edges
5. `VisualContext` - 16 edges
6. `AuraCameraManager` - 15 edges
7. `AuraModule` - 13 edges
8. `BinaryKnowledgeBase` - 13 edges
9. `VisionModule` - 13 edges
10. `MainActivity` - 13 edges

## Surprising Connections (you probably didn't know these)
- `MiniLM Vector RAG Retrieval` --semantically_similar_to--> `Offline RAG Specification & Embedding`  [INFERRED] [semantically similar]
  docs/ARCHITECTURE.md → llm_rag/README.md
- `Academic Research Paper Deliverables` --references--> `Clean Architecture & System Design`  [INFERRED]
  paper/README.md → docs/ARCHITECTURE.md
- `Aura Machina Overview` --references--> `Clean Architecture & System Design`  [EXTRACTED]
  README.md → docs/ARCHITECTURE.md
- `Latency, Memory & Battery Performance Budgets` --conceptually_related_to--> `Target Hardware Specifications`  [INFERRED]
  benchmarks/README.md → README.md
- `On-Device Vision Pipeline` --references--> `Object Detection Label Sets`  [INFERRED]
  docs/ARCHITECTURE.md → android_app/app/src/main/assets/labels/k10b_labels.txt

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **On-Device Multimodal AI Diagnostic Pipeline** — docs_architecture_vision_pipeline, docs_architecture_rag_retrieval_system, docs_architecture_gemma_llm_engine, docs_architecture_audio_diagnostic_engine [INFERRED 0.95]

## Communities (26 total, 17 thin omitted)

### Community 0 - "Model Preparation Tooling & Scripts"
Cohesion: 0.08
Nodes (27): main(), parse_args(), main(), parse_args(), write_string(), main(), parse_args(), read_string() (+19 more)

### Community 1 - "Multimodal Sensor Fusion & Spatial Matching"
Cohesion: 0.08
Nodes (26): DefaultMultimodalFusion, ElementType, DETECTED_COMPONENT, OCR_TEXT, UnifiedElement, BoundingBox, Detection, MachineComponent (+18 more)

### Community 2 - "Knowledge Base & Vector Search"
Cohesion: 0.07
Nodes (4): KnowledgeBase, OcrModule, SpeechToTextModule, AuraViewModel

### Community 3 - "MediaPipe LLM Inference Engine"
Cohesion: 0.11
Nodes (4): MediaPipeLlmEngine, BinaryKnowledgeBase, KnowledgeChunkRecord, LlmEngine

### Community 4 - "Hilt Dependency Injection & Config"
Cohesion: 0.17
Nodes (4): ModelConfig, AuraModule, TfliteEmbeddingModule, EmbeddingModule

### Community 10 - "Whisper JNI Native Bridge"
Cohesion: 0.22
Nodes (3): Java_com_auramachina_data_speech_WhisperCppSpeechToTextModule_freeContext(), Java_com_auramachina_data_speech_WhisperCppSpeechToTextModule_initContext(), Java_com_auramachina_data_speech_WhisperCppSpeechToTextModule_transcribe()

### Community 11 - "System Architecture & Core Docs"
Cohesion: 0.15
Nodes (13): Object Detection Label Sets, MiniLM WordPiece Vocabulary, Audio Diagnostic & Whisper Engine, Gemma On-Device LLM Inference, MiniLM Vector RAG Retrieval, Clean Architecture & System Design, On-Device Vision Pipeline, INT8 Post-Training Quantization (+5 more)

### Community 15 - "Domain Result & Error Types"
Cohesion: 0.50
Nodes (3): AuraResult, Failure, Success

### Community 17 - "Hardware Specs & Performance Budgets"
Cohesion: 0.67
Nodes (3): Latency, Memory & Battery Performance Budgets, Testing & On-Device Validation Protocol, Target Hardware Specifications

## Knowledge Gaps
- **28 isolated node(s):** `DETECTED_COMPONENT`, `OCR_TEXT`, `Success`, `Failure`, `Alternator` (+23 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 126 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AuraViewModel` connect `Knowledge Base & Vector Search` to `Multimodal Sensor Fusion & Spatial Matching`, `MediaPipe LLM Inference Engine`, `Hilt Dependency Injection & Config`, `Android UI & Main Activity`, `TFLite Vision & YOLO Inference`, `Audio Processing & Spectrogram Analysis`?**
  _High betweenness centrality (0.071) - this node is a cross-community bridge._
- **What connects `DETECTED_COMPONENT`, `OCR_TEXT`, `Success` to the rest of the system?**
  _28 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Model Preparation Tooling & Scripts` be split into smaller, more focused modules?**
  _Cohesion score 0.08344988344988345 - nodes in this community are weakly interconnected._
- **Why does `VisionModule` connect `TFLite Vision & YOLO Inference` to `Multimodal Sensor Fusion & Spatial Matching`, `Knowledge Base & Vector Search`, `Hilt Dependency Injection & Config`, `CameraX Frame Capture & Control`?**
  _High betweenness centrality (0.055) - this node is a cross-community bridge._
- **Should `Multimodal Sensor Fusion & Spatial Matching` be split into smaller, more focused modules?**
  _Cohesion score 0.0786308973172988 - nodes in this community are weakly interconnected._
- **Why does `Detection` connect `Multimodal Sensor Fusion & Spatial Matching` to `Android UI & Main Activity`, `TFLite Vision & YOLO Inference`?**
  _High betweenness centrality (0.049) - this node is a cross-community bridge._
- **Should `Knowledge Base & Vector Search` be split into smaller, more focused modules?**
  _Cohesion score 0.0748663101604278 - nodes in this community are weakly interconnected._