package com.auramachina.domain.model

data class RetrievedChunk(
    val id: String,
    val title: String,
    val text: String,
    val score: Float,
    val source: String
)
