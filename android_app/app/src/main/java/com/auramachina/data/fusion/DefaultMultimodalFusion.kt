package com.auramachina.data.fusion

import com.auramachina.domain.model.BoundingBox
import com.auramachina.domain.model.FusionResult
import com.auramachina.domain.model.RetrievedChunk
import com.auramachina.domain.model.VisualContext
import com.auramachina.domain.repository.MultimodalFusion
import javax.inject.Inject
import kotlin.math.sqrt

data class UnifiedElement(
    val id: String,
    val type: ElementType,
    val label: String,
    val centerX: Float,
    val centerY: Float,
    val boundingBox: BoundingBox
)

enum class ElementType {
    DETECTED_COMPONENT,
    OCR_TEXT
}

class DefaultMultimodalFusion @Inject constructor() : MultimodalFusion {
    override fun fuse(
        visualContext: VisualContext,
        retrievedChunks: List<RetrievedChunk>,
        userQuestion: String
    ): FusionResult {
        // 1. Map detections (Path A) and OCR texts (Path B) to UnifiedElements
        val elements = mutableListOf<UnifiedElement>()
        
        visualContext.detections.forEachIndexed { index, det ->
            val box = det.boundingBox
            elements.add(
                UnifiedElement(
                    id = "component_$index",
                    type = ElementType.DETECTED_COMPONENT,
                    label = det.label.displayName,
                    centerX = (box.left + box.right) / 2f,
                    centerY = (box.top + box.bottom) / 2f,
                    boundingBox = box
                )
            )
        }

        visualContext.ocrTexts.forEachIndexed { index, ocr ->
            val box = ocr.boundingBox
            elements.add(
                UnifiedElement(
                    id = "ocr_$index",
                    type = ElementType.OCR_TEXT,
                    label = ocr.text,
                    centerX = (box.left + box.right) / 2f,
                    centerY = (box.top + box.bottom) / 2f,
                    boundingBox = box
                )
            )
        }

        // 2. Compute geometric relationships
        val components = elements.filter { it.type == ElementType.DETECTED_COMPONENT }
        val texts = elements.filter { it.type == ElementType.OCR_TEXT }
        val spatialRelationships = mutableListOf<String>()

        for (comp in components) {
            for (text in texts) {
                val dist = calculateDistance(comp.centerX, comp.centerY, text.centerX, text.centerY)
                val isOverlapping = checkOverlap(comp.boundingBox, text.boundingBox)
                
                when {
                    isOverlapping -> {
                        spatialRelationships.add(
                            "- Label '${text.label}' overlaps ${comp.label} (overlap distance: ${"%.2f".format(dist)} units)"
                        )
                    }
                    dist <= 0.25f -> {
                        spatialRelationships.add(
                            "- Label '${text.label}' is adjacent to ${comp.label} (distance: ${"%.2f".format(dist)} units)"
                        )
                    }
                }
            }
        }

        // 3. Format components list
        val componentsStr = components.joinToString("\n") {
            "- ${it.label} at (${"%.2f".format(it.centerX)}, ${"%.2f".format(it.centerY)})"
        }.ifBlank { "- No components detected in view" }

        // 4. Format OCR labels list
        val ocrStr = texts.joinToString("\n") {
            "- '${it.label}' at (${"%.2f".format(it.centerX)}, ${"%.2f".format(it.centerY)})"
        }.ifBlank { "- No text labels detected in view" }

        // 5. Format spatial relationships
        val relationshipsStr = spatialRelationships.joinToString("\n")
            .ifBlank { "- No spatial relationships detected between components and text labels" }

        // 6. Format maintenance knowledge
        val knowledge = retrievedChunks.joinToString(separator = "\n\n") { chunk ->
            "Source: ${chunk.title} (${chunk.source})\n${chunk.text}"
        }.ifBlank { "No diagnostic documentation available." }

        // 7. Synthesize prompt template
        val prompt = """
            You are Aura Machina, an offline diagnostic assistant for industrial machines.
            Analyze the scene details below and answer the technician's question.

            [CRITICAL INSTRUCTION]
            Use the pre-computed spatial relationships as ground truth.
            Do not perform geometry calculations on raw coordinates yourself.
            If a label is stated as overlapping or adjacent to a component, treat it as physically associated with that component.

            === VISUAL SCENE DIAGNOSTICS ===
            Detected Components:
            $componentsStr

            Text Labels Found in Scene:
            $ocrStr

            Resolved Spatial Associations:
            $relationshipsStr

            === RETRIEVED MAINTENANCE MANUALS & PROCEDURES ===
            $knowledge

            === TECHNICIAN QUESTION ===
            $userQuestion

            Answer with:
            1. Identified Component Status
            2. Evidence from Visual Context (mention labels and associations)
            3. Actionable Checks (referencing retrieved manuals)
            4. Safety Precautions
        """.trimIndent()

        return FusionResult(prompt, visualContext, retrievedChunks, userQuestion)
    }

    private fun calculateDistance(x1: Float, y1: Float, x2: Float, y2: Float): Float {
        val dx = x1 - x2
        val dy = y1 - y2
        return sqrt(dx * dx + dy * dy)
    }

    private fun checkOverlap(box1: BoundingBox, box2: BoundingBox): Boolean {
        return box1.left < box2.right &&
               box1.right > box2.left &&
               box1.top < box2.bottom &&
               box1.bottom > box2.top
    }
}
