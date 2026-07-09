package com.auramachina.presentation.overlay

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.view.View
import com.auramachina.domain.model.Detection

class OverlayView(context: Context) : View(context) {
    private val boxPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(56, 189, 248)
        style = Paint.Style.STROKE
        strokeWidth = 4f
    }
    private val labelPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textSize = 32f
    }
    private var detections: List<Detection> = emptyList()

    fun setDetections(items: List<Detection>) {
        detections = items
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        detections.forEach { detection ->
            val box = detection.boundingBox
            canvas.drawRect(box.left, box.top, box.right, box.bottom, boxPaint)
            canvas.drawText(
                "${detection.label.displayName} ${"%.0f".format(detection.confidence * 100)}%",
                box.left,
                (box.top - 8f).coerceAtLeast(32f),
                labelPaint
            )
        }
    }
}
