package com.auramachina.data.llm

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GemmaTurnTest {

    @Test
    fun testGemmaTurn() {
        val result = gemmaTurn("x")
        assertTrue("Expected prompt to start with user turn header", result.startsWith("<start_of_turn>user\n"))
        assertTrue("Expected prompt to end with model turn header", result.endsWith("<start_of_turn>model\n"))
        val count = result.split("x").size - 1
        assertEquals("Expected 'x' to appear exactly once", 1, count)
    }
}
