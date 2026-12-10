package com.auramachina.data.fusion

import com.auramachina.domain.model.BoundingBox
import com.auramachina.domain.model.Detection
import com.auramachina.domain.model.MachineComponent
import com.auramachina.domain.model.OcrText
import com.auramachina.domain.model.RetrievedChunk
import com.auramachina.domain.model.VisualContext
import org.junit.Assert.assertTrue
import org.junit.Test

class DefaultMultimodalFusionTest {

    @Test
    fun testFusionGeometricRelations() {
        val fusion = DefaultMultimodalFusion()

        // 1. Create a Bearing detection and an overlapping OCR label
        val bearingDetection = Detection(
            component = null,
            label = "Bearing",
            confidence = 0.95f,
            boundingBox = BoundingBox(0.2f, 0.2f, 0.4f, 0.4f)
        )
        val bearingLabel = OcrText(
            text = "PART: 09-BEAR",
            confidence = 0.99f,
            boundingBox = BoundingBox(0.22f, 0.22f, 0.38f, 0.38f)
        )

        // 2. Create a Bolt detection and an adjacent OCR label (centroid distance ~0.12)
        val boltDetection = Detection(
            component = null,
            label = "Bolt",
            confidence = 0.88f,
            boundingBox = BoundingBox(0.5f, 0.1f, 0.6f, 0.2f)
        )
        val boltLabel = OcrText(
            text = "TORQUE: 45Nm",
            confidence = 0.91f,
            boundingBox = BoundingBox(0.62f, 0.12f, 0.75f, 0.18f)
        )

        val visualContext = VisualContext(
            detections = listOf(bearingDetection, boltDetection),
            ocrTexts = listOf(bearingLabel, boltLabel),
            frameTimestampMs = 12345L
        )

        val retrievedChunks = listOf(
            RetrievedChunk(
                id = "chunk_0",
                title = "Gearbox Manual",
                text = "Bolts must be torqued to 45Nm to prevent vibration damage.",
                score = 0.9f,
                source = "manual_v2.pdf"
            )
        )

        val result = fusion.fuse(
            visualContext = visualContext,
            retrievedChunks = retrievedChunks,
            userQuestion = "How do I secure the mounting?"
        )

        val prompt = result.prompt

        // Verification checks
        assertTrue("Prompt should list Bearing component", prompt.contains("Bearing at (0.30, 0.30)"))
        assertTrue("Prompt should list Bolt component", prompt.contains("Bolt at (0.55, 0.15)"))
        assertTrue("Prompt should list OCR label PART: 09-BEAR", prompt.contains("'PART: 09-BEAR' at (0.30, 0.30)"))
        assertTrue("Prompt should list OCR label TORQUE: 45Nm", prompt.contains("'TORQUE: 45Nm' at (0.69, 0.15)"))
        assertTrue(
            "Prompt should identify overlapping Bearing label relationship",
            prompt.contains("Label 'PART: 09-BEAR' overlaps Bearing")
        )
        assertTrue(
            "Prompt should identify adjacent Bolt label relationship",
            prompt.contains("Label 'TORQUE: 45Nm' is adjacent to Bolt")
        )
        assertTrue("Prompt should contain retrieved manual knowledge", prompt.contains("Gearbox Manual"))
        assertTrue("Prompt should contain technician question", prompt.contains("How do I secure the mounting?"))
    }
}
