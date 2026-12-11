package com.auramachina.domain.repository

import android.graphics.Bitmap
import com.auramachina.domain.model.Detection
import com.auramachina.domain.model.FusionResult
import com.auramachina.domain.model.RetrievedChunk
import com.auramachina.domain.model.VisualContext
import kotlinx.coroutines.flow.Flow

interface VisionModule {
    suspend fun initialize()
    fun isInitialized(): Boolean
    suspend fun detect(bitmap: Bitmap, timestampMs: Long): List<Detection>
    fun close()
}

interface AudioProcessor {
    fun record(): Flow<FloatArray>
    suspend fun stop()
}

interface SpeechToTextModule {
    suspend fun loadModel(modelPath: String): Boolean
    suspend fun transcribe(samples: FloatArray): String
    fun unloadModel()
}

interface EmbeddingModule {
    suspend fun embed(text: String): FloatArray
}

interface KnowledgeBase {
    suspend fun load()
    suspend fun retrieve(queryEmbedding: FloatArray, topK: Int): List<RetrievedChunk>
}

interface MultimodalFusion {
    fun fuse(
        visualContext: VisualContext,
        retrievedChunks: List<RetrievedChunk>,
        userQuestion: String
    ): FusionResult
}

interface LlmEngine {
    suspend fun initialize()
    fun generate(prompt: String): Flow<String>
    fun close()
}

interface OcrModule {
    suspend fun loadModel(): Boolean
    suspend fun runOcr(bitmap: android.graphics.Bitmap): List<com.auramachina.domain.model.OcrText>
    fun unloadModel()
}
