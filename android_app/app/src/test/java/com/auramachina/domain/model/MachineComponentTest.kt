package com.auramachina.domain.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import java.io.File

class MachineComponentTest {

    @Test
    fun labelsFileMatchesMachineComponentEnum() {
        val candidates = listOf(
            File("src/main/assets/labels/coco_labels.txt"),
            File("app/src/main/assets/labels/coco_labels.txt")
        )
        val labelsFile = candidates.firstOrNull { it.exists() }
            ?: error("Could not locate coco_labels.txt from ${File(".").absolutePath}")

        val labels = labelsFile.readLines()
            .map { it.trim() }
            .filter { it.isNotEmpty() }

        assertEquals(
            "Labels file line count must match MachineComponent enum entry count",
            MachineComponent.entries.size,
            labels.size
        )

        labels.forEachIndexed { idx, labelStr ->
            val matched = MachineComponent.entries.firstOrNull {
                it.displayName.replace(" ", "").equals(labelStr.replace(" ", ""), ignoreCase = true) ||
                    it.name.equals(labelStr.replace("_", ""), ignoreCase = true)
            }
            assertNotNull("Label '$labelStr' at index $idx must map to a MachineComponent entry", matched)
        }
    }
}
