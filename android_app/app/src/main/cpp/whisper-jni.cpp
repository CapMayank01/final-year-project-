#include <jni.h>
#include <string>
#include <vector>
#include "whisper.h"

extern "C" {

JNIEXPORT jlong JNICALL
Java_com_auramachina_data_speech_WhisperCppSpeechToTextModule_initContext(
    JNIEnv *env,
    jobject thiz,
    jstring model_path
) {
    const char *path = env->GetStringUTFChars(model_path, nullptr);
    struct whisper_context *ctx = whisper_init_from_file(path);
    env->ReleaseStringUTFChars(model_path, path);
    return reinterpret_cast<jlong>(ctx);
}

JNIEXPORT jstring JNICALL
Java_com_auramachina_data_speech_WhisperCppSpeechToTextModule_transcribe(
    JNIEnv *env,
    jobject thiz,
    jlong context_ptr,
    jfloatArray samples
) {
    auto *ctx = reinterpret_cast<struct whisper_context *>(context_ptr);
    if (!ctx) return env->NewStringUTF("");

    jfloat *pcm = env->GetFloatArrayElements(samples, nullptr);
    jsize len = env->GetArrayLength(samples);

    struct whisper_full_params params = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    params.print_progress = false;
    params.print_special = false;
    params.print_realtime = false;
    params.print_timestamps = false;
    params.translate = false;
    params.language = "en";
    params.n_threads = 4;

    std::string text = "";
    if (whisper_full(ctx, params, pcm, len) == 0) {
        int n_segments = whisper_full_n_segments(ctx);
        for (int i = 0; i < n_segments; ++i) {
            text += whisper_full_get_segment_text(ctx, i);
        }
    }

    env->ReleaseFloatArrayElements(samples, pcm, JNI_ABORT);
    return env->NewStringUTF(text.c_str());
}

JNIEXPORT void JNICALL
Java_com_auramachina_data_speech_WhisperCppSpeechToTextModule_freeContext(
    JNIEnv *env,
    jobject thiz,
    jlong context_ptr
) {
    auto *ctx = reinterpret_cast<struct whisper_context *>(context_ptr);
    if (ctx) {
        whisper_free(ctx);
    }
}

}
