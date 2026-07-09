package com.auramachina.domain.model

data class OcrText(
    val text: String,
    val confidence: Float,
    val boundingBox: BoundingBox
)
