package com.auramachina.data.ocr

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Point
import com.auramachina.domain.model.BoundingBox
import com.auramachina.domain.model.OcrText
import com.auramachina.domain.repository.OcrModule
import com.equationl.paddleocr4android.OCR
import com.equationl.paddleocr4android.OcrConfig
import com.equationl.paddleocr4android.bean.OcrResult
import com.equationl.paddleocr4android.callback.OcrInitCallback
import com.equationl.paddleocr4android.Util.paddle.OcrResultModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import javax.inject.Inject
import kotlin.coroutines.resume

class PaddleOcrModule @Inject constructor(
    private val context: Context
) : OcrModule {
    private var ocrEngine: OCR? = null

    override suspend fun loadModel(): Boolean = withContext(Dispatchers.Main) {
        if (ocrEngine != null) return@withContext true
        suspendCancellableCoroutine { continuation ->
            val config = OcrConfig().apply {
                modelPath = "models"
            }
            val engine = OCR(context)
            engine.initModel(config, object : OcrInitCallback {
                override fun onSuccess() {
                    ocrEngine = engine
                    continuation.resume(true)
                }

                override fun onFail(e: Throwable) {
                    continuation.resume(false)
                }
            })
        }
    }

    override suspend fun runOcr(bitmap: Bitmap): List<OcrText> = withContext(Dispatchers.Default) {
        val engine = ocrEngine ?: return@withContext emptyList()
        val runResult = engine.runSync(bitmap)
        val result: OcrResult = runResult.getOrNull() ?: return@withContext emptyList()
        val rawResult: List<OcrResultModel> = result.outputRawResult
        
        val outList = mutableListOf<OcrText>()
        val width = bitmap.width.toFloat()
        val height = bitmap.height.toFloat()

        for (item in rawResult) {
            val text = item.label ?: continue
            val confidence = item.confidence
            val pts: List<Point>? = item.points
            
            val left = pts?.minOfOrNull { it.x }?.toFloat() ?: 0f
            val top = pts?.minOfOrNull { it.y }?.toFloat() ?: 0f
            val right = pts?.maxOfOrNull { it.x }?.toFloat() ?: 0f
            val bottom = pts?.maxOfOrNull { it.y }?.toFloat() ?: 0f

            outList.add(
                OcrText(
                    text = text,
                    confidence = confidence,
                    boundingBox = BoundingBox(
                        left = if (width > 0f) left / width else 0f,
                        top = if (height > 0f) top / height else 0f,
                        right = if (width > 0f) right / width else 1f,
                        bottom = if (height > 0f) bottom / height else 1f
                    )
                )
            )
        }
        outList
    }

    override fun unloadModel() {
        ocrEngine?.releaseModel()
        ocrEngine = null
    }
}
