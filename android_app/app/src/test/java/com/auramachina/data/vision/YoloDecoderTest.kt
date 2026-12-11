package com.auramachina.data.vision

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class YoloDecoderTest {
    private fun outputFor(boxes: List<TestBox>, classCount: Int = 41): Array<Array<FloatArray>> =
        Array(1) {
            Array(4 + classCount) { row ->
                FloatArray(8400) { candidate ->
                    val box = boxes.getOrNull(candidate)
                    if (box == null) 0f else when (row) {
                        0 -> box.cx
                        1 -> box.cy
                        2 -> box.w
                        3 -> box.h
                        else -> if (row - 4 == box.classIndex) box.score else 0f
                    }
                }
            }
        }

    private data class TestBox(
        val cx: Float,
        val cy: Float,
        val w: Float,
        val h: Float,
        val classIndex: Int,
        val score: Float
    )

    private val letterbox = LetterboxInfo(1f, 0f, 0f, 640, 640)

    @Test
    fun sameClassOverlapKeepsOne() {
        val boxes = listOf(
            TestBox(0.5f, 0.5f, 0.4f, 0.4f, 0, 0.9f),
            TestBox(0.52f, 0.52f, 0.4f, 0.4f, 0, 0.8f)
        )
        val result = YoloDecoder.decode(outputFor(boxes), 41, 0.25f, 0.45f, 100, letterbox, true)
        assertEquals(1, result.size)
    }

    @Test
    fun differentClassesBothKept() {
        val boxes = listOf(
            TestBox(0.5f, 0.5f, 0.4f, 0.4f, 0, 0.9f),
            TestBox(0.52f, 0.52f, 0.4f, 0.4f, 1, 0.8f)
        )
        val result = YoloDecoder.decode(outputFor(boxes), 41, 0.25f, 0.45f, 100, letterbox, true)
        assertEquals(2, result.size)
    }

    @Test
    fun belowThresholdIsEmpty() {
        val boxes = listOf(TestBox(0.5f, 0.5f, 0.2f, 0.2f, 0, 0.1f))
        val result = YoloDecoder.decode(outputFor(boxes), 41, 0.25f, 0.45f, 100, letterbox, true)
        assertTrue(result.isEmpty())
    }

    @Test
    fun letterboxBoxMapsToOriginalCoordinates() {
        val box = TestBox(0.5f, 0.5f, 0.2f, 0.2f, 0, 0.9f)
        val output = outputFor(listOf(box))
        val letterboxed = LetterboxInfo(0.5f, 20f, 40f, 800, 600)
        val result = YoloDecoder.decode(output, 41, 0.25f, 0.45f, 100, letterboxed, true)
        assertEquals(1, result.size)
        assertEquals(472f, result[0].left, 0.01f)
        assertEquals(432f, result[0].top, 0.01f)
        assertEquals(728f, result[0].right, 0.01f)
        assertEquals(600f, result[0].bottom, 0.01f)
    }
}
