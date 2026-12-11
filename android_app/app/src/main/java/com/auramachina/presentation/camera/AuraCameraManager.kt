package com.auramachina.presentation.camera

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Matrix
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import com.auramachina.domain.model.VisualContext
import com.auramachina.domain.repository.VisionModule
import kotlinx.coroutines.runBlocking
import java.nio.ByteBuffer
import java.util.concurrent.Executors

class AuraCameraManager(
    private val context: Context,
    private val lifecycleOwner: LifecycleOwner,
    private val previewView: PreviewView,
    private val visionModule: VisionModule,
    private val onVisualContext: (VisualContext) -> Unit
) {
    private val executor = Executors.newSingleThreadExecutor()
    private var cameraProvider: ProcessCameraProvider? = null
    private var llmActive = false

    fun initialize() {
        val providerFuture = ProcessCameraProvider.getInstance(context)
        providerFuture.addListener({
            cameraProvider = providerFuture.get()
            bind()
        }, ContextCompat.getMainExecutor(context))
    }

    fun start() {
        bind()
    }

    fun stop() {
        cameraProvider?.unbindAll()
    }

    fun setLlmActive(active: Boolean) {
        llmActive = active
    }

    private fun bind() {
        val provider = cameraProvider ?: return
        val preview = Preview.Builder().build().also {
            it.setSurfaceProvider(previewView.surfaceProvider)
        }
        val analysis = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
            .build()
            .also { analyzer ->
                analyzer.setAnalyzer(executor) { imageProxy ->
                    val adaptiveModulo = if (llmActive) 6 else 2
                    if (imageProxy.imageInfo.timestamp % adaptiveModulo == 0L) {
                        try {
                            if (visionModule.isInitialized()) {
                                val bitmap = imageProxy.toBitmapCustom()
                                val detections = runBlocking {
                                    visionModule.detect(bitmap, imageProxy.imageInfo.timestamp)
                                }
                                onVisualContext(
                                    VisualContext(
                                        detections = detections,
                                        ocrTexts = emptyList(),
                                        frameTimestampMs = imageProxy.imageInfo.timestamp / 1_000_000,
                                        imageWidth = bitmap.width,
                                        imageHeight = bitmap.height
                                    )
                                )
                            } else {
                                // No initialized model -> emit empty context without throwing exceptions
                                onVisualContext(
                                    VisualContext(
                                        detections = emptyList(),
                                        ocrTexts = emptyList(),
                                        frameTimestampMs = imageProxy.imageInfo.timestamp / 1_000_000,
                                        imageWidth = 0,
                                        imageHeight = 0
                                    )
                                )
                            }
                        } catch (e: Exception) {
                            e.printStackTrace()
                        }
                    }
                    imageProxy.close()
                }
            }
        provider.unbindAll()
        provider.bindToLifecycle(lifecycleOwner, CameraSelector.DEFAULT_BACK_CAMERA, preview, analysis)
    }

    private fun ImageProxy.toBitmapCustom(): Bitmap {
        val plane = planes[0]
        val buffer = plane.buffer
        buffer.rewind()

        val width = width
        val height = height
        val pixelStride = plane.pixelStride
        val rowStride = plane.rowStride

        val bitmap = if (rowStride == width * pixelStride) {
            val bmp = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
            bmp.copyPixelsFromBuffer(buffer)
            bmp
        } else {
            // CameraX planes can have padding bytes at the end of each row
            val cleanBuffer = ByteBuffer.allocateDirect(width * height * 4)
            val rowBytes = width * pixelStride
            val tempRow = ByteArray(rowBytes)
            for (row in 0 until height) {
                buffer.position(row * rowStride)
                buffer.get(tempRow, 0, rowBytes)
                cleanBuffer.put(tempRow)
            }
            cleanBuffer.rewind()
            val bmp = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
            bmp.copyPixelsFromBuffer(cleanBuffer)
            bmp
        }

        val rotation = imageInfo.rotationDegrees
        return if (rotation != 0) {
            val matrix = Matrix().apply { postRotate(rotation.toFloat()) }
            val rotatedBitmap = Bitmap.createBitmap(bitmap, 0, 0, width, height, matrix, true)
            if (rotatedBitmap != bitmap) {
                bitmap.recycle()
            }
            rotatedBitmap
        } else {
            bitmap
        }
    }
}
