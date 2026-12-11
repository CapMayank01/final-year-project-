package com.auramachina.data.speech

import android.content.Context
import com.auramachina.domain.repository.SpeechToTextModule
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import javax.inject.Inject

class WhisperCppSpeechToTextModule @Inject constructor(
    private val context: Context
) : SpeechToTextModule {
    private var contextPtr: Long = 0
    private var libraryLoaded = false

    override suspend fun loadModel(modelPath: String): Boolean = withContext(Dispatchers.IO) {
        if (!libraryLoaded) {
            try {
                System.loadLibrary("whisper-jni")
                libraryLoaded = true
            } catch (e: UnsatisfiedLinkError) {
                e.printStackTrace()
                return@withContext false
            }
        }
        if (contextPtr != 0L) return@withContext true
        try {
            val localFile = if (!modelPath.startsWith("/") && (modelPath.endsWith(".bin") || modelPath.contains("models/"))) {
                val cacheFile = File(context.cacheDir, modelPath.substringAfterLast("/"))
                if (!cacheFile.exists()) {
                    context.assets.open(modelPath).use { input ->
                        cacheFile.outputStream().use { output ->
                            input.copyTo(output)
                        }
                    }
                }
                cacheFile.absolutePath
            } else {
                modelPath
            }

            contextPtr = initContext(localFile)
            contextPtr != 0L
        } catch (e: Exception) {
            e.printStackTrace()
            false
        }
    }

    override suspend fun transcribe(samples: FloatArray): String = withContext(Dispatchers.Default) {
        if (contextPtr == 0L) return@withContext ""
        transcribe(contextPtr, samples)
    }

    override fun unloadModel() {
        if (contextPtr != 0L) {
            freeContext(contextPtr)
            contextPtr = 0L
        }
    }

    private external fun initContext(modelPath: String): Long
    private external fun transcribe(contextPtr: Long, samples: FloatArray): String
    private external fun freeContext(contextPtr: Long)
}
