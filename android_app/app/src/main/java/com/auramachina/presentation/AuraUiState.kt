package com.auramachina.presentation

import com.auramachina.domain.model.Detection

sealed class AuraUiState {
    data object Loading : AuraUiState()
    data class Ready(
        val detections: List<Detection> = emptyList(),
        val frameWidth: Int = 0,
        val frameHeight: Int = 0,
        val transcript: String = "",
        val response: String = "",
        val isListening: Boolean = false,
        val isGenerating: Boolean = false
    ) : AuraUiState()
    data class Error(val message: String) : AuraUiState()
}
