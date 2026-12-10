package com.auramachina.domain.model

data class VisualContext(
    val detections: List<Detection>,
    val ocrTexts: List<OcrText> = emptyList(),
    val frameTimestampMs: Long,
    val imageWidth: Int = 0,
    val imageHeight: Int = 0
) {
    val summary: String =
        detections
            .groupBy { it.label }
            .entries
            .joinToString { (label, items) -> "$label: ${items.size}" }
            .ifBlank { "No machine components detected" }
}
