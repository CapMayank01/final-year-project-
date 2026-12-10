package com.auramachina.presentation

import android.Manifest
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.FrameLayout
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.view.PreviewView
import androidx.lifecycle.lifecycleScope
import com.auramachina.presentation.camera.AuraCameraManager
import com.auramachina.presentation.overlay.OverlayView
import dagger.hilt.android.AndroidEntryPoint
import kotlinx.coroutines.launch
import android.util.Log
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : AppCompatActivity() {
    private val viewModel: AuraViewModel by viewModels()
    
    @Inject
    lateinit var visionModule: com.auramachina.domain.repository.VisionModule

    private lateinit var overlayView: OverlayView
    private lateinit var cameraManager: AuraCameraManager
    private lateinit var statusText: TextView

    private val permissions = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        if (grants.values.all { it }) {
            viewModel.initialize()
            cameraManager.initialize()
        } else {
            statusText.text = "Camera and microphone permissions are required."
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val previewView = PreviewView(this)
        overlayView = OverlayView(this)
        statusText = TextView(this).apply {
            setTextColor(0xFFF8FAFC.toInt())
            textSize = 14f
            setPadding(24, 24, 24, 24)
        }
        val askButton = Button(this).apply {
            text = "Diagnose"
            setOnClickListener { 
                Log.d("AuraMachina", "Diagnose button clicked")
                viewModel.submitQuestion("What should I inspect first?") 
            }
        }
        val root = FrameLayout(this).apply {
            setBackgroundColor(0xFF101418.toInt())
            addView(previewView, FrameLayout.LayoutParams(-1, -1))
            addView(overlayView, FrameLayout.LayoutParams(-1, -1))
            addView(statusText, FrameLayout.LayoutParams(-1, -2, Gravity.TOP))
            addView(askButton, FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL))
        }
        setContentView(root)

        // Inject/obtain vision module from Hilt entry point or inject directly
        cameraManager = AuraCameraManager(
            context = this,
            lifecycleOwner = this,
            previewView = previewView,
            visionModule = visionModule,
            onVisualContext = viewModel::updateVisualContext
        )

        lifecycleScope.launch {
            viewModel.uiState.collect { state ->
                when (state) {
                    AuraUiState.Loading -> statusText.text = "Starting Aura Machina..."
                    is AuraUiState.Ready -> {
                        overlayView.setFrameSize(state.frameWidth, state.frameHeight)
                        overlayView.setDetections(state.detections)
                        statusText.text = state.response.ifBlank { state.transcript.ifBlank { "Ready" } }
                    }
                    is AuraUiState.Error -> statusText.text = state.message
                }
            }
        }

        permissions.launch(arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO))
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (level >= TRIM_MEMORY_RUNNING_CRITICAL) {
            viewModel.onLowMemoryTrim()
        }
    }

    override fun onStart() {
        super.onStart()
        if (::cameraManager.isInitialized) cameraManager.start()
    }

    override fun onStop() {
        if (::cameraManager.isInitialized) cameraManager.stop()
        super.onStop()
    }
}
