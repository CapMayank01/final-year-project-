package com.auramachina.data.vision

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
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
        val inputShape = interpreter?.getInputTensor(0)?.shape()
        val outputShape = interpreter?.getOutputTensor(0)?.shape()
        if (!inputShape.contentEquals(intArrayOf(1, 3, 640, 640))) {
            Log.e("TfliteVisionModule", "Unexpected input shape: ${inputShape?.joinToString()}")
        }
        val expectedOutputShape = intArrayOf(1, 4 + labels.size, 8400)
        if (!outputShape.contentEquals(expectedOutputShape)) {
            Log.e("TfliteVisionModule", "Unexpected output shape: ${outputShape?.joinToString()}, expected ${expectedOutputShape.joinToString()}")
        }
        require(labels.size == 41) { "Run 2 requires 41 labels, found ${labels.size}" }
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
            val (input, letterbox) = preprocess(bitmap)
            val classCount = labels.size
            require(classCount == 41)
            val output = Array(1) { Array(4 + classCount) { FloatArray(8400) } }
            activeInterpreter.run(input, output)
            postprocess(YoloDecoder.decode(
                output,
                classCount,
                config.visionConfidenceThreshold,
                config.visionNmsIouThreshold,
                config.visionMaxDetections,
                letterbox,
                config.visionBoxScaleFraction
            ))
        }

    override fun close() {
        interpreter?.close()
        interpreter = null
        gpuDelegate?.close()
        gpuDelegate = null
        isModuleInitialized = false
    }

    private fun preprocess(bitmap: Bitmap): Pair<ByteBuffer, LetterboxInfo> {
        val scale = minOf(
            config.visionInputSize.toFloat() / bitmap.width,
            config.visionInputSize.toFloat() / bitmap.height
        )
        val scaledWidth = (bitmap.width * scale).toInt()
        val scaledHeight = (bitmap.height * scale).toInt()
        val padX = (config.visionInputSize - scaledWidth) / 2f
        val padY = (config.visionInputSize - scaledHeight) / 2f
        val scaled = Bitmap.createScaledBitmap(bitmap, scaledWidth, scaledHeight, true)
        val letterboxBitmap = Bitmap.createBitmap(config.visionInputSize, config.visionInputSize, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(letterboxBitmap)
        canvas.drawColor(Color.rgb(114, 114, 114))
        canvas.drawBitmap(scaled, padX, padY, null)
        val buffer = ByteBuffer
            .allocateDirect(config.visionInputSize * config.visionInputSize * 3 * 4)
            .order(ByteOrder.nativeOrder())
        val pixels = IntArray(config.visionInputSize * config.visionInputSize)
        letterboxBitmap.getPixels(pixels, 0, config.visionInputSize, 0, 0, config.visionInputSize, config.visionInputSize)
        for (channel in 0 until 3) {
            pixels.forEach { pixel ->
                val value = when (channel) {
                    0 -> (pixel shr 16) and 0xFF
                    1 -> (pixel shr 8) and 0xFF
                    else -> pixel and 0xFF
                }
                buffer.putFloat(value / 255f)
            }
        }
        buffer.rewind()
        scaled.recycle()
        letterboxBitmap.recycle()
        return Pair(
            buffer,
            LetterboxInfo(scale, padX, padY, bitmap.width, bitmap.height)
        )
    }

    private fun postprocess(rows: List<DecodedYoloBox>): List<Detection> {
        return rows.map { row ->
            val classIndex = row.classIndex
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
                confidence = row.confidence,
                boundingBox = BoundingBox(
                    left = row.left,
                    top = row.top,
                    right = row.right,
                    bottom = row.bottom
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
