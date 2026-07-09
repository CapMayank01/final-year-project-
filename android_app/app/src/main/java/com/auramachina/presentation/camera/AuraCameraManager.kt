package com.auramachina.presentation.camera

import android.content.Context
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import com.auramachina.domain.model.VisualContext
import java.util.concurrent.Executors

class AuraCameraManager(
    private val context: Context,
    private val lifecycleOwner: LifecycleOwner,
    private val previewView: PreviewView,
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
                        onVisualContext(VisualContext(emptyList(), imageProxy.imageInfo.timestamp / 1_000_000))
                    }
                    imageProxy.close()
                }
            }
        provider.unbindAll()
        provider.bindToLifecycle(lifecycleOwner, CameraSelector.DEFAULT_BACK_CAMERA, preview, analysis)
    }
}
