package com.auramachina.data.vision

import kotlin.math.max
import kotlin.math.min

data class LetterboxInfo(
    val scale: Float,
    val padX: Float,
    val padY: Float,
    val originalWidth: Int,
    val originalHeight: Int
)

data class DecodedYoloBox(
    val classIndex: Int,
    val confidence: Float,
    val left: Float,
    val top: Float,
    val right: Float,
    val bottom: Float
)

object YoloDecoder {
    fun decode(
        output: Array<Array<FloatArray>>,
        classCount: Int,
        confidenceThreshold: Float,
        iouThreshold: Float,
        maxDetections: Int,
        letterbox: LetterboxInfo,
        boxScaleFraction: Boolean
    ): List<DecodedYoloBox> {
        require(output.size == 1)
        require(output[0].size == 4 + classCount)
        require(output[0][0].size >= 8400)

        val candidates = mutableListOf<DecodedYoloBox>()
        val rowCount = output[0][0].size
        for (candidateIndex in 0 until rowCount) {
            var bestClass = 0
            var bestScore = output[0][4][candidateIndex]
            for (classIndex in 1 until classCount) {
                val score = output[0][4 + classIndex][candidateIndex]
                if (score > bestScore) {
                    bestScore = score
                    bestClass = classIndex
                }
            }
            if (bestScore < confidenceThreshold) continue

            var cx = output[0][0][candidateIndex]
            var cy = output[0][1][candidateIndex]
            var width = output[0][2][candidateIndex]
            var height = output[0][3][candidateIndex]
            if (boxScaleFraction) {
                cx *= 640f
                cy *= 640f
                width *= 640f
                height *= 640f
            }

            val left = ((cx - width / 2f - letterbox.padX) / letterbox.scale)
                .coerceIn(0f, letterbox.originalWidth.toFloat())
            val top = ((cy - height / 2f - letterbox.padY) / letterbox.scale)
                .coerceIn(0f, letterbox.originalHeight.toFloat())
            val right = ((cx + width / 2f - letterbox.padX) / letterbox.scale)
                .coerceIn(0f, letterbox.originalWidth.toFloat())
            val bottom = ((cy + height / 2f - letterbox.padY) / letterbox.scale)
                .coerceIn(0f, letterbox.originalHeight.toFloat())
            candidates.add(DecodedYoloBox(bestClass, bestScore, left, top, right, bottom))
        }

        val kept = mutableListOf<DecodedYoloBox>()
        for (classIndex in 0 until classCount) {
            val classCandidates = candidates
                .filter { it.classIndex == classIndex }
                .sortedByDescending { it.confidence }
                .toMutableList()
            val classKept = mutableListOf<DecodedYoloBox>()
            while (classCandidates.isNotEmpty()) {
                val selected = classCandidates.removeAt(0)
                classKept.add(selected)
                classCandidates.removeAll { iou(selected, it) > iouThreshold }
            }
            kept.addAll(classKept)
        }
        return kept.sortedByDescending { it.confidence }.take(maxDetections)
    }

    fun iou(first: DecodedYoloBox, second: DecodedYoloBox): Float {
        val left = max(first.left, second.left)
        val top = max(first.top, second.top)
        val right = min(first.right, second.right)
        val bottom = min(first.bottom, second.bottom)
        val intersection = max(0f, right - left) * max(0f, bottom - top)
        val firstArea = max(0f, first.right - first.left) * max(0f, first.bottom - first.top)
        val secondArea = max(0f, second.right - second.left) * max(0f, second.bottom - second.top)
        return intersection / (firstArea + secondArea - intersection + 1e-9f)
    }
}
