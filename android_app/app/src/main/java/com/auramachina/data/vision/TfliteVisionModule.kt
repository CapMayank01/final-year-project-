package com.auramachina.data.vision

import android.content.Context
import android.graphics.Bitmap
import com.auramachina.data.config.ModelConfig
import com.auramachina.domain.model.BoundingBox
import com.auramachina.domain.model.Detection
import com.auramachina.domain.model.MachineComponent
import com.auramachina.domain.repository.VisionModule
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.tensorflow.lite.Interpreter
import org.tensorflow.lite.gpu.CompatibilityList
import org.tensorflow.lite.gpu.GpuDelegate
import java.nio.ByteBuffer
import java.nio.ByteOrder
import javax.inject.Inject

class TfliteVisionModule @Inject constructor(
    private val context: Context,
    private val config: ModelConfig
) : VisionModule {
    private var gpuDelegate: GpuDelegate? = null
    private var interpreter: Interpreter? = null

    override suspend fun initialize(): Unit = withContext(Dispatchers.Default) {
        val options = Interpreter.Options().apply {
            setUseNNAPI(true)
            if (CompatibilityList().isDelegateSupportedOnThisDevice) {
                gpuDelegate = GpuDelegate()
                addDelegate(gpuDelegate)
            }
            setNumThreads(4)
        }
        interpreter = Interpreter(loadAsset(config.yoloModelAsset), options)
    }

    override suspend fun detect(bitmap: Bitmap, timestampMs: Long): List<Detection> =
        withContext(Dispatchers.Default) {
            val activeInterpreter = requireNotNull(interpreter) { "VisionModule is not initialized." }
            val input = preprocess(bitmap)
            val output = Array(1) { Array(300) { FloatArray(6) } }
            activeInterpreter.run(input, output)
            postprocess(output.first(), bitmap.width, bitmap.height)
        }

    override fun close() {
        interpreter?.close()
        interpreter = null
        gpuDelegate?.close()
        gpuDelegate = null
    }

    private fun preprocess(bitmap: Bitmap): ByteBuffer {
        val scaled = Bitmap.createScaledBitmap(bitmap, config.visionInputSize, config.visionInputSize, true)
        val buffer = ByteBuffer
            .allocateDirect(config.visionInputSize * config.visionInputSize * 3)
            .order(ByteOrder.nativeOrder())
        val pixels = IntArray(config.visionInputSize * config.visionInputSize)
        scaled.getPixels(pixels, 0, config.visionInputSize, 0, 0, config.visionInputSize, config.visionInputSize)
        pixels.forEach { pixel ->
            buffer.put(((pixel shr 16) and 0xFF).toByte())
            buffer.put(((pixel shr 8) and 0xFF).toByte())
            buffer.put((pixel and 0xFF).toByte())
        }
        buffer.rewind()
        return buffer
    }

    private fun postprocess(rows: Array<FloatArray>, imageWidth: Int, imageHeight: Int): List<Detection> {
        return rows.mapNotNull { row ->
            val confidence = row[4]
            val classIndex = row[5].toInt()
            val label = MachineComponent.entries.getOrNull(classIndex)
            if (confidence < 0.35f || label == null) return@mapNotNull null
            Detection(
                label = label,
                confidence = confidence,
                boundingBox = BoundingBox(
                    left = row[0] * imageWidth,
                    top = row[1] * imageHeight,
                    right = row[2] * imageWidth,
                    bottom = row[3] * imageHeight
                )
            )
        }
    }

    private fun loadAsset(assetPath: String): ByteBuffer {
        context.assets.openFd(assetPath).use { descriptor ->
            val input = descriptor.createInputStream()
            val bytes = ByteArray(descriptor.length.toInt())
            input.use { it.read(bytes) }
            return ByteBuffer.allocateDirect(bytes.size).put(bytes).also { it.rewind() }
        }
    }
}
