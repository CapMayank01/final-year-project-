package com.auramachina.presentation

import android.os.SystemClock
import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.auramachina.data.config.ModelConfig
import com.auramachina.domain.model.VisualContext
import com.auramachina.domain.repository.EmbeddingModule
import com.auramachina.domain.repository.KnowledgeBase
import com.auramachina.domain.repository.LlmEngine
import com.auramachina.domain.repository.MultimodalFusion
import com.auramachina.domain.repository.AudioProcessor
import com.auramachina.domain.repository.OcrModule
import com.auramachina.domain.repository.SpeechToTextModule
import com.auramachina.domain.repository.VisionModule
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class AuraViewModel @Inject constructor(
    private val visionModule: VisionModule,
    private val embeddingModule: EmbeddingModule,
    private val knowledgeBase: KnowledgeBase,
    private val fusion: MultimodalFusion,
    private val llmEngine: LlmEngine,
    private val speechToTextModule: SpeechToTextModule,
    private val audioProcessor: AudioProcessor,
    private val ocrModule: OcrModule,
    private val config: ModelConfig
) : ViewModel() {
    private val _uiState = MutableStateFlow<AuraUiState>(AuraUiState.Loading)
    val uiState: StateFlow<AuraUiState> = _uiState.asStateFlow()

    private var latestVisualContext = VisualContext(emptyList(), emptyList(), 0L)
    private var recordingJob: kotlinx.coroutines.Job? = null
    private val audioChunks = mutableListOf<FloatArray>()

    fun initialize() {
        android.util.Log.d("AuraMachina", "initialize() called - starting Vision, KB, and LLM initialization")
        viewModelScope.launch {
            runCatching {
                android.util.Log.d("AuraMachina", "Initializing VisionModule...")
                visionModule.initialize()
                android.util.Log.d("AuraMachina", "Initializing KnowledgeBase...")
                knowledgeBase.load()
                android.util.Log.d("AuraMachina", "Initializing LlmEngine...")
                llmEngine.initialize()
            }.onSuccess {
                android.util.Log.d("AuraMachina", "Initialization successful! System is Ready.")
                _uiState.value = AuraUiState.Ready()
            }.onFailure { error ->
                android.util.Log.e("AuraMachina", "Initialization FAILED", error)
                _uiState.value = AuraUiState.Error(error.message ?: "Initialization failed")
            }
        }
    }

    fun startListening() {
        viewModelScope.launch {
            val ready = (_uiState.value as? AuraUiState.Ready) ?: AuraUiState.Ready()
            _uiState.value = ready.copy(isListening = true, transcript = "Initializing microphone...")
            
            // 1. Lazy load the model file from config
            val loaded = speechToTextModule.loadModel(config.whisperModelAsset)
            if (!loaded) {
                _uiState.value = ready.copy(isListening = false, response = "Failed to load speech model")
                return@launch
            }
            
            _uiState.value = ready.copy(isListening = true, transcript = "Listening...")
            audioChunks.clear()
            
            // 2. Start capturing audio chunks
            recordingJob = launch {
                try {
                    audioProcessor.record().collect { chunk ->
                        audioChunks.add(chunk)
                    }
                } catch (e: Exception) {
                    val current = (_uiState.value as? AuraUiState.Ready) ?: AuraUiState.Ready()
                    _uiState.value = current.copy(isListening = false, response = "Recording error: ${e.message}")
                }
            }
        }
    }

    fun stopListening() {
        viewModelScope.launch {
            val ready = (_uiState.value as? AuraUiState.Ready) ?: AuraUiState.Ready()
            _uiState.value = ready.copy(isListening = false, transcript = "Processing speech...")
            
            // 1. Stop recording audio
            recordingJob?.cancel()
            recordingJob = null
            audioProcessor.stop()
            
            // 2. Flatten accumulated float array chunks
            val totalSize = audioChunks.sumOf { it.size }
            if (totalSize == 0) {
                _uiState.value = ready.copy(transcript = "", response = "No speech detected")
                speechToTextModule.unloadModel()
                return@launch
            }
            val flatSamples = FloatArray(totalSize)
            var offset = 0
            for (chunk in audioChunks) {
                chunk.copyInto(flatSamples, offset)
                offset += chunk.size
            }
            audioChunks.clear()
            
            // 3. Transcribe audio
            runCatching {
                speechToTextModule.transcribe(flatSamples)
            }.onSuccess { text ->
                // 4. Immediately unload model to free ~270MB RAM before generating LLM response
                speechToTextModule.unloadModel()
                if (text.isNotBlank()) {
                    submitQuestion(text)
                } else {
                    _uiState.value = ready.copy(transcript = "", response = "Could not understand speech")
                }
            }.onFailure { error ->
                speechToTextModule.unloadModel()
                _uiState.value = ready.copy(transcript = "", response = "Transcription failed: ${error.message}")
            }
        }
    }

    fun submitQuestion(question: String, bitmap: android.graphics.Bitmap? = null) {
        android.util.Log.d("AuraMachina", "submitQuestion() called with: question='$question'")
        viewModelScope.launch {
            val t0 = SystemClock.elapsedRealtime()
            val ready = (_uiState.value as? AuraUiState.Ready) ?: AuraUiState.Ready()
            _uiState.value = ready.copy(transcript = question, response = "", isGenerating = true)
            try {
                // 1. Perform OCR extraction if a frame bitmap is provided
                val ocrStart = SystemClock.elapsedRealtime()
                val ocrTexts = if (bitmap != null) {
                    android.util.Log.d("AuraMachina", "Loading OCR Model...")
                    val loaded = ocrModule.loadModel()
                    if (loaded) {
                        android.util.Log.d("AuraMachina", "Running OCR...")
                        val results = ocrModule.runOcr(bitmap)
                        ocrModule.unloadModel() // Immediately release ~120MB RAM
                        results
                    } else {
                        android.util.Log.w("AuraMachina", "OCR model loading failed")
                        emptyList()
                    }
                } else {
                    emptyList()
                }
                val tOcr = SystemClock.elapsedRealtime() - ocrStart
                Log.d("AuraMachina", "T_ocr=$tOcr")

                // 2. Fuse OCR texts with latest visual context
                val fusedVisualContext = latestVisualContext.copy(ocrTexts = ocrTexts)

                val embedStart = SystemClock.elapsedRealtime()
                val embedding = embeddingModule.embed(question)
                val tEmbed = SystemClock.elapsedRealtime() - embedStart
                Log.d("AuraMachina", "T_embed=$tEmbed")
                
                val retrieveStart = SystemClock.elapsedRealtime()
                val chunks = knowledgeBase.retrieve(embedding, config.topK)
                val tRetrieve = SystemClock.elapsedRealtime() - retrieveStart
                Log.d("AuraMachina", "T_retrieve=$tRetrieve")
                
                val fuseStart = SystemClock.elapsedRealtime()
                val fusionResult = fusion.fuse(fusedVisualContext, chunks, question)
                val tFuse = SystemClock.elapsedRealtime() - fuseStart
                Log.d("AuraMachina", "T_fuse=$tFuse")
                Log.d("AuraMachina", "prompt.length=${fusionResult.prompt.length}")
                
                val llmStart = SystemClock.elapsedRealtime()
                var firstTokenLogged = false
                try {
                    val builder = StringBuilder()
                    android.util.Log.d("AuraMachina", "Calling llmEngine.generate()")
                    llmEngine.generate(fusionResult.prompt).collect { token ->
                        if (!firstTokenLogged) {
                            val tLlmFirstToken = SystemClock.elapsedRealtime() - llmStart
                            Log.d("AuraMachina", "T_llm_first_token=$tLlmFirstToken")
                            firstTokenLogged = true
                        }
                        builder.append(token)
                        val currentReady = (_uiState.value as? AuraUiState.Ready) ?: ready
                        _uiState.value = currentReady.copy(
                            transcript = question,
                            response = builder.toString(),
                            isGenerating = true
                        )
                    }
                    val tLlmTotal = SystemClock.elapsedRealtime() - llmStart
                    Log.d("AuraMachina", "T_llm_total=$tLlmTotal")
                    val tTotal = SystemClock.elapsedRealtime() - t0
                    Log.d("AuraMachina", "T_total=$tTotal")
                    android.util.Log.d("AuraMachina", "LLM Generation complete")
                    val current = _uiState.value as? AuraUiState.Ready
                    if (current != null) _uiState.value = current.copy(isGenerating = false)
                } catch (llmError: Exception) {
                    if (llmError is CancellationException) throw llmError
                    val tLlmTotal = SystemClock.elapsedRealtime() - llmStart
                    Log.d("AuraMachina", "T_llm_total=$tLlmTotal")
                    val tTotal = SystemClock.elapsedRealtime() - t0
                    Log.d("AuraMachina", "T_total=$tTotal")
                    android.util.Log.e("AuraMachina", "LLM generation error, falling back", llmError)
                    val fallbackResponse = generateFallbackResponse(fusedVisualContext, chunks, question)
                    val currentReady = (_uiState.value as? AuraUiState.Ready) ?: ready
                    _uiState.value = currentReady.copy(
                        transcript = question,
                        response = fallbackResponse,
                        isGenerating = false
                    )
                }
            } catch (pipelineError: Exception) {
                if (pipelineError is CancellationException) throw pipelineError
                android.util.Log.e("AuraMachina", "Pipeline error during submitQuestion", pipelineError)
                _uiState.value = AuraUiState.Error(pipelineError.message ?: "Analysis failed")
            }
        }
    }

    fun onLowMemoryTrim() {
        llmEngine.close()
        ocrModule.unloadModel()
        speechToTextModule.unloadModel()
    }

    private fun generateFallbackResponse(
        visualContext: VisualContext,
        chunks: List<com.auramachina.domain.model.RetrievedChunk>,
        question: String
    ): String = buildString {
        append("Diagnostic Fallback Mode Active (Low RAM / LLM Staged Out)\n\n")
        
        val detectionsList = visualContext.detections.joinToString { it.label }
        if (detectionsList.isNotEmpty()) {
            append("Detected Components: $detectionsList\n\n")
        } else {
            append("No components detected in field of view.\n\n")
        }

        val ocrList = visualContext.ocrTexts.joinToString { it.text }
        if (ocrList.isNotEmpty()) {
            append("Detected Text Labels: $ocrList\n\n")
        }
        
        if (chunks.isNotEmpty()) {
            append("Relevant Diagnostics & Procedures:\n")
            chunks.forEach { chunk ->
                append("- [${chunk.title}]: ${chunk.text} (Source: ${chunk.source})\n")
            }
        } else {
            append("No specific documentation retrieved for question: \"$question\".\n")
        }
    }

    fun updateVisualContext(context: VisualContext) {
        latestVisualContext = context
        val ready = _uiState.value as? AuraUiState.Ready ?: return
        _uiState.value = ready.copy(
            detections = context.detections,
            frameWidth = context.imageWidth,
            frameHeight = context.imageHeight
        )
    }

    override fun onCleared() {
        visionModule.close()
        llmEngine.close()
        ocrModule.unloadModel()
        speechToTextModule.unloadModel()
        super.onCleared()
    }
}
