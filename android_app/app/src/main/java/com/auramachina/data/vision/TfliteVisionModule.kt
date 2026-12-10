package com.auramachina.data.vision

import android.content.Context
import android.graphics.Bitmap
import android.util.Log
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
    private var isModuleInitialized = false
    private var labels: List<String> = emptyList()

    override fun isInitialized(): Boolean = isModuleInitialized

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
        labels = loadLabels(config.labelsAsset)
        isModuleInitialized = true
    }

    private fun loadLabels(assetPath: String): List<String> {
        context.assets.open(assetPath).bufferedReader().use { reader ->
            return reader.readLines().map { it.trim() }.filter { it.isNotEmpty() }
        }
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
        isModuleInitialized = false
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
            if (confidence < 0.35f) return@mapNotNull null
            val classIndex = row[5].toInt()
            val labelStr = labels.getOrNull(classIndex) ?: run {
                Log.w("TfliteVisionModule", "Unknown class index: $classIndex")
                "unknown_$classIndex"
            }
            val component = MachineComponent.entries.firstOrNull {
                it.displayName.replace(" ", "").equals(labelStr.replace(" ", ""), ignoreCase = true) ||
                it.name.equals(labelStr.replace("_", ""), ignoreCase = true)
            }
            if (component == null) {
                Log.w("TfliteVisionModule", "Unmapped label: $labelStr")
            }
            Detection(
                component = component,
                label = labelStr,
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
