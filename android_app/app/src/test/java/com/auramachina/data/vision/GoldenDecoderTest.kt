package com.auramachina.data.vision

import com.google.gson.JsonParser
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.InputStreamReader

class GoldenDecoderTest {
    private val goldenResources = listOf(
        "/golden/rf_WhatsApp-Image-2023-06-28-at-9-56-55-AM_jpeg_jpg.rf.7669e2b4dc45ce0bf50276a2242bb928.json",
        "/golden/rf_WhatsApp-Image-2024-07-15-at-12-39-28-PM_jpeg_jpg.rf.2ac4597a8dadaf637be4af419e782f67.json",
        "/golden/rf_-325-_png_jpg.rf.29c12cd5e907479fd00cbe66e7474337.json"
    )

    @Test
    fun realModelOutputsMatchReferenceDetections() {
        goldenResources.forEach { resource ->
            val stream = requireNotNull(javaClass.getResourceAsStream(resource)) {
                "Missing golden resource $resource"
            }
            val fixture = InputStreamReader(stream).use { JsonParser.parseReader(it).asJsonObject }
            val candidates = fixture.getAsJsonArray("candidates")
            val output = Array(1) { Array(45) { FloatArray(8400) } }
            candidates.forEach { element ->
                val candidate = element.asJsonObject
                val index = candidate.get("index").asInt
                val values = candidate.getAsJsonArray("values")
                require(values.size() == 45) { "Expected 45 values for candidate $index in $resource" }
                values.forEachIndexed { row, value ->
                    output[0][row][index] = value.asFloat
                }
            }

            val letterboxJson = fixture.getAsJsonObject("letterbox")
            val letterbox = LetterboxInfo(
                scale = letterboxJson.get("scale").asFloat,
                padX = letterboxJson.get("pad_x").asFloat,
                padY = letterboxJson.get("pad_y").asFloat,
                originalWidth = fixture.get("width").asInt,
                originalHeight = fixture.get("height").asInt
            )
            val actual = YoloDecoder.decode(
                output = output,
                classCount = 41,
                confidenceThreshold = fixture.get("confidence_threshold").asFloat,
                iouThreshold = fixture.get("iou_threshold").asFloat,
                maxDetections = fixture.get("max_detections").asInt,
                letterbox = letterbox,
                boxScaleFraction = fixture.get("box_scale_fraction").asBoolean
            )
            val expected = fixture.getAsJsonArray("expected")

            assertEquals("Detection count mismatch for $resource", expected.size(), actual.size)
            actual.indices.forEach { index ->
                val expectedBox = expected[index].asJsonObject
                val actualBox = actual[index]
                assertEquals(
                    "Class mismatch at detection $index for $resource; expected=$expectedBox actual=$actualBox",
                    expectedBox.get("class_id").asInt,
                    actualBox.classIndex
                )
                assertEquals(
                    "Score mismatch at detection $index for $resource; expected=$expectedBox actual=$actualBox",
                    expectedBox.get("score").asFloat,
                    actualBox.confidence,
                    1e-3f
                )
                assertEquals(
                    "x1 mismatch at detection $index for $resource; expected=$expectedBox actual=$actualBox",
                    expectedBox.get("x1").asFloat,
                    actualBox.left,
                    1f
                )
                assertEquals(
                    "y1 mismatch at detection $index for $resource; expected=$expectedBox actual=$actualBox",
                    expectedBox.get("y1").asFloat,
                    actualBox.top,
                    1f
                )
                assertEquals(
                    "x2 mismatch at detection $index for $resource; expected=$expectedBox actual=$actualBox",
                    expectedBox.get("x2").asFloat,
                    actualBox.right,
                    1f
                )
                assertEquals(
                    "y2 mismatch at detection $index for $resource; expected=$expectedBox actual=$actualBox",
                    expectedBox.get("y2").asFloat,
                    actualBox.bottom,
                    1f
                )
            }
        }
    }
}
