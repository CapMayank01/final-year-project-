package com.auramachina.domain.model

data class VisualContext(
    val detections: List<Detection>,
    val ocrTexts: List<OcrText> = emptyList(),
    val frameTimestampMs: Long
) {
    val summary: String =
        detections
            .groupBy { it.label }
            .entries
            .joinToString { (component, items) -> "${component.displayName}: ${items.size}" }
            .ifBlank { "No machine components detected" }
}
