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

    private var partialResultListener: ((String?, Boolean) -> Unit)? = null

    override suspend fun initialize(): Unit = withContext(Dispatchers.IO) {
        android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: initialize() started")
        try {
            modelFile = copyAssetToInternalFile(config.gemmaModelAsset)
            val path = modelFile?.absolutePath ?: error("Failed to locate staged Gemma model file.")
            android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: Gemma task path = $path")
            val options = LlmInference.LlmInferenceOptions.builder()
                .setModelPath(path)
                .setMaxTokens(config.maxTokens) // maxTokens must cover prompt + output (1024)
                .setResultListener { partialResult, done ->
                    partialResultListener?.invoke(partialResult, done)
                }
                .build()
            android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: Creating LlmInference instance...")
            llmInference = LlmInference.createFromOptions(context, options)
            initialized = true
            android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: initialize() successfully completed")
        } catch (e: Exception) {
            android.util.Log.e("AuraMachina", "MediaPipeLlmEngine: initialize() threw exception", e)
            throw e
        }
    }

    override fun generate(prompt: String): Flow<String> = callbackFlow {
        val formattedPrompt = gemmaTurn(prompt)
        android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: generate() invoked with prompt length: ${formattedPrompt.length}")
        if (!initialized) {
            initialize()
        }
        val inference = llmInference ?: error("LlmInference is not initialized.")
        partialResultListener = { partialResult, done ->
            if (partialResult != null) {
                trySend(partialResult)
            }
            if (done) {
                android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: result listener marked 'done'")
                close()
            }
        }
        try {
            android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: executing generateResponseAsync()")
            inference.generateResponseAsync(formattedPrompt)
        } catch (e: Exception) {
            android.util.Log.e("AuraMachina", "MediaPipeLlmEngine: generateResponseAsync failed", e)
            close(e)
        }
        awaitClose {
            partialResultListener = null
        }
    }

    override fun close() {
        android.util.Log.d("AuraMachina", "MediaPipeLlmEngine: close() invoked")
        llmInference?.close()
        llmInference = null
        initialized = false
    }

    private fun copyAssetToInternalFile(assetPath: String): File {
        val fileName = assetPath.substringAfterLast('/')
        val target = File(context.filesDir, fileName)
        if (target.exists() && target.length() > 0) return target

        val temp = File(context.filesDir, "$fileName.tmp")
        if (temp.exists()) {
            temp.delete()
        }
        context.assets.open(assetPath).use { input ->
            temp.outputStream().use { output -> input.copyTo(output) }
        }
        if (target.exists()) {
            target.delete()
        }
        check(temp.renameTo(target)) { "Failed to rename ${temp.name} to ${target.name}" }
        return target
    }
}

fun gemmaTurn(prompt: String): String =
    "<start_of_turn>user\n$prompt<end_of_turn>\n<start_of_turn>model\n"
