package com.auramachina.data.rag

import android.content.Context
import com.auramachina.data.config.ModelConfig
import com.auramachina.domain.model.RetrievedChunk
import com.auramachina.domain.repository.KnowledgeBase
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.DataInputStream
import javax.inject.Inject
import kotlin.math.sqrt

class BinaryKnowledgeBase @Inject constructor(
    private val context: Context,
    private val config: ModelConfig
) : KnowledgeBase {
    private var chunks: List<KnowledgeChunkRecord> = emptyList()

    override suspend fun load(): Unit = withContext(Dispatchers.IO) {
        context.assets.open(config.knowledgeBaseAsset).use { input ->
            DataInputStream(input.buffered()).use { stream ->
                val magic = ByteArray(MAGIC.size)
                stream.readFully(magic)
                require(magic.contentEquals(MAGIC)) { "Invalid knowledge base header." }
                val count = stream.readLittleEndianInt()
                val dimension = stream.readLittleEndianInt()
                require(dimension == config.embeddingDimension) {
                    "Knowledge base embeddings must be ${config.embeddingDimension}-dimensional."
                }
                chunks = List(count) {
                    KnowledgeChunkRecord(
                        id = stream.readSizedString(),
                        title = stream.readSizedString(),
                        source = stream.readSizedString(),
                        text = stream.readSizedString(),
                        embedding = FloatArray(dimension) { stream.readLittleEndianFloat() }
                    )
                }
            }
        }
    }

    override suspend fun retrieve(queryEmbedding: FloatArray, topK: Int): List<RetrievedChunk> =
        withContext(Dispatchers.Default) {
            require(queryEmbedding.size == config.embeddingDimension) {
                "Query embedding must be ${config.embeddingDimension}-dimensional."
            }
            chunks
                .asSequence()
                .map { record -> record to cosine(queryEmbedding, record.embedding) }
                .sortedByDescending { it.second }
                .take(topK)
                .map { (record, score) ->
                    RetrievedChunk(
                        id = record.id,
                        title = record.title,
                        text = record.text,
                        score = score,
                        source = record.source
                    )
                }
                .toList()
        }

    private fun cosine(a: FloatArray, b: FloatArray): Float {
        var dot = 0.0
        var normA = 0.0
        var normB = 0.0
        for (index in a.indices) {
            dot += a[index] * b[index]
            normA += a[index] * a[index]
            normB += b[index] * b[index]
        }
        if (normA == 0.0 || normB == 0.0) return 0f
        return (dot / (sqrt(normA) * sqrt(normB))).toFloat()
    }

    private fun DataInputStream.readLittleEndianInt(): Int {
        val b0 = readUnsignedByte()
        val b1 = readUnsignedByte()
        val b2 = readUnsignedByte()
        val b3 = readUnsignedByte()
        return b0 or (b1 shl 8) or (b2 shl 16) or (b3 shl 24)
    }

    private fun DataInputStream.readLittleEndianFloat(): Float =
        Float.fromBits(readLittleEndianInt())

    private fun DataInputStream.readSizedString(): String {
        val size = readLittleEndianInt()
        val bytes = ByteArray(size)
        readFully(bytes)
        return bytes.toString(Charsets.UTF_8)
    }

    private companion object {
        val MAGIC = byteArrayOf('A'.code.toByte(), 'M'.code.toByte(), 'K'.code.toByte(), 'B'.code.toByte(), '1'.code.toByte())
    }
}

data class KnowledgeChunkRecord(
    val id: String,
    val title: String,
    val text: String,
    val source: String,
    val embedding: FloatArray
)
