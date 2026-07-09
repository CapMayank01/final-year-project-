package com.auramachina.data.llm

import android.content.Context
import com.auramachina.data.config.ModelConfig
import com.auramachina.domain.repository.LlmEngine
import com.google.mediapipe.tasks.genai.llminference.LlmInference
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.withContext
import java.io.File
import javax.inject.Inject

class MediaPipeLlmEngine @Inject constructor(
    private val context: Context,
    private val config: ModelConfig
) : LlmEngine {
    private var initialized = false
    private var modelFile: File? = null
    private var llmInference: LlmInference? = null

    override suspend fun initialize(): Unit = withContext(Dispatchers.IO) {
        modelFile = copyAssetToInternalFile(config.gemmaModelAsset)
        val path = modelFile?.absolutePath ?: error("Failed to locate staged Gemma model file.")
        val options = LlmInference.LlmInferenceOptions.builder()
            .setModelPath(path)
            .setMaxTokens(config.maxGeneratedTokens)
            .build()
        llmInference = LlmInference.createFromOptions(context, options)
        initialized = true
    }

    override fun generate(prompt: String): Flow<String> = callbackFlow {
        check(initialized) { "LlmEngine is not initialized." }
        val inference = llmInference ?: error("LlmInference is not initialized.")
        try {
            inference.generateResponseAsync(prompt) { partialResult, done ->
                trySend(partialResult)
                if (done) {
                    close()
                }
            }
        } catch (e: Exception) {
            close(e)
        }
        awaitClose {
            // Note: MediaPipe tasks-genai does not expose a way to cancel a specific running generation,
            // but closing the channel prevents further emissions.
        }
    }

    override fun close() {
        llmInference?.close()
        llmInference = null
        initialized = false
    }

    private fun copyAssetToInternalFile(assetPath: String): File {
        val target = File(context.filesDir, assetPath.substringAfterLast('/'))
        if (target.exists() && target.length() > 0) return target
        context.assets.open(assetPath).use { input ->
            target.outputStream().use { output -> input.copyTo(output) }
        }
        return target
    }
}
