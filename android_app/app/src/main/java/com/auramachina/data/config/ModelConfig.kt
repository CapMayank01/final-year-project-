package com.auramachina.data.config

data class ModelConfig(
    val yoloModelAsset: String = "models/yolo_run2_w8a32.tflite",
    val labelsAsset: String = "labels/coco_labels.txt",
    val whisperModelAsset: String = "models/whisper_tiny_int8.tflite",
    val embeddingModelAsset: String = "models/minilm_l6_v2_int8.tflite",
    val knowledgeBaseAsset: String = "knowledge_base/knowledge_base.bin",
    val gemmaModelAsset: String = "models/gemma_3_1b_int4.task",
    val visionInputSize: Int = 640,
    // run 2, 41 classes, int8 weights + float32 activations, val mAP50 0.635 (Ultralytics val), preliminary
    val visionConfidenceThreshold: Float = 0.25f,
    val visionNmsIouThreshold: Float = 0.45f,
    val visionMaxDetections: Int = 100,
    val visionBoxScaleFraction: Boolean = true,
    val embeddingDimension: Int = 384,
    val topK: Int = 4,
    val maxTokens: Int = 1024
)
