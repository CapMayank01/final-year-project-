package com.auramachina.domain.model

data class FusionResult(
    val prompt: String,
    val visualContext: VisualContext,
    val retrievedChunks: List<RetrievedChunk>,
    val userQuestion: String
)
