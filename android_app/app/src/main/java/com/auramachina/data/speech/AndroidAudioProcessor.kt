package com.auramachina.data.speech

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import androidx.core.content.ContextCompat
import com.auramachina.domain.repository.AudioProcessor
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.launch
import javax.inject.Inject
import kotlin.math.abs

class AndroidAudioProcessor @Inject constructor(
    private val context: Context
) : AudioProcessor {
    private var recorder: AudioRecord? = null

    override fun record(): Flow<FloatArray> = callbackFlow {
        check(ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            "RECORD_AUDIO permission is required."
        }
        val sampleRate = 16_000
        val minBuffer = AudioRecord.getMinBufferSize(
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT
        )
        val bufferSize = minBuffer.coerceAtLeast(sampleRate)
        val activeRecorder = AudioRecord(
            MediaRecorder.AudioSource.VOICE_RECOGNITION,
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            bufferSize
        )
        recorder = activeRecorder
        activeRecorder.startRecording()
        val job = launch(Dispatchers.IO) {
            val pcm = ShortArray(bufferSize / 2)
            while (!isClosedForSend) {
                val read = activeRecorder.read(pcm, 0, pcm.size)
                if (read > 0) {
                    val samples = FloatArray(read) { index -> pcm[index] / 32768f }
                    if (samples.averageEnergy() > 0.002f) trySend(samples)
                }
            }
        }
        awaitClose {
            job.cancel()
            activeRecorder.stop()
            activeRecorder.release()
            recorder = null
        }
    }

    override suspend fun stop() {
        recorder?.stop()
    }

    private fun FloatArray.averageEnergy(): Float =
        if (isEmpty()) 0f else sumOf { abs(it).toDouble() }.toFloat() / size
}
