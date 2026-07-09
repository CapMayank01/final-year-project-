package com.auramachina.data.di

import android.content.Context
import com.auramachina.data.config.ModelConfig
import com.auramachina.data.fusion.DefaultMultimodalFusion
import com.auramachina.data.llm.MediaPipeLlmEngine
import com.auramachina.data.rag.BinaryKnowledgeBase
import com.auramachina.data.ocr.PaddleOcrModule
import com.auramachina.data.speech.AndroidAudioProcessor
import com.auramachina.data.speech.WhisperCppSpeechToTextModule
import com.auramachina.data.text.TfliteEmbeddingModule
import com.auramachina.data.vision.TfliteVisionModule
import com.auramachina.domain.repository.AudioProcessor
import com.auramachina.domain.repository.EmbeddingModule
import com.auramachina.domain.repository.KnowledgeBase
import com.auramachina.domain.repository.LlmEngine
import com.auramachina.domain.repository.MultimodalFusion
import com.auramachina.domain.repository.OcrModule
import com.auramachina.domain.repository.SpeechToTextModule
import com.auramachina.domain.repository.VisionModule
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object AuraModule {
    @Provides
    @Singleton
    fun provideModelConfig(): ModelConfig = ModelConfig()

    @Provides
    @Singleton
    fun provideVisionModule(
        @ApplicationContext context: Context,
        config: ModelConfig
    ): VisionModule = TfliteVisionModule(context, config)

    @Provides
    @Singleton
    fun provideAudioProcessor(@ApplicationContext context: Context): AudioProcessor =
        AndroidAudioProcessor(context)

    @Provides
    @Singleton
    fun provideSpeechToTextModule(
        @ApplicationContext context: Context
    ): SpeechToTextModule = WhisperCppSpeechToTextModule(context)

    @Provides
    @Singleton
    fun provideOcrModule(
        @ApplicationContext context: Context
    ): OcrModule = PaddleOcrModule(context)

    @Provides
    @Singleton
    fun provideEmbeddingModule(
        @ApplicationContext context: Context,
        config: ModelConfig
    ): EmbeddingModule = TfliteEmbeddingModule(context, config)

    @Provides
    @Singleton
    fun provideKnowledgeBase(
        @ApplicationContext context: Context,
        config: ModelConfig
    ): KnowledgeBase = BinaryKnowledgeBase(context, config)

    @Provides
    @Singleton
    fun provideFusion(): MultimodalFusion = DefaultMultimodalFusion()

    @Provides
    @Singleton
    fun provideLlmEngine(
        @ApplicationContext context: Context,
        config: ModelConfig
    ): LlmEngine = MediaPipeLlmEngine(context, config)
}
