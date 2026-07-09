package com.auramachina.data.text

import android.content.Context
import com.auramachina.data.config.ModelConfig
import com.auramachina.domain.repository.EmbeddingModule
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.tensorflow.lite.Interpreter
import java.nio.ByteBuffer
import javax.inject.Inject

class TfliteEmbeddingModule @Inject constructor(
    private val context: Context,
    private val config: ModelConfig
) : EmbeddingModule {
    private val interpreter: Interpreter by lazy {
        Interpreter(loadAsset(config.embeddingModelAsset))
    }
    private val tokenizer by lazy {
        BertTokenizer(context)
    }

    override suspend fun embed(text: String): FloatArray = withContext(Dispatchers.Default) {
        val input = arrayOf(tokenizer.tokenize(text))
        val output = Array(1) { FloatArray(config.embeddingDimension) }
        interpreter.run(input, output)
        output.first().normalize()
    }

    private fun loadAsset(assetPath: String): ByteBuffer {
        context.assets.openFd(assetPath).use { descriptor ->
            val input = descriptor.createInputStream()
            val bytes = ByteArray(descriptor.length.toInt())
            input.use { it.read(bytes) }
            return ByteBuffer.allocateDirect(bytes.size).put(bytes).also { it.rewind() }
        }
    }

    private fun FloatArray.normalize(): FloatArray {
        val norm = kotlin.math.sqrt(sumOf { (it * it).toDouble() }).toFloat()
        if (norm == 0f) return this
        for (index in indices) this[index] /= norm
        return this
    }
}
