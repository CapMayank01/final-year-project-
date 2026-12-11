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
    private var frameWidth: Int = 0
    private var frameHeight: Int = 0

    fun setFrameSize(width: Int, height: Int) {
        frameWidth = width
        frameHeight = height
    }

    fun setDetections(items: List<Detection>) {
        detections = items
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val scaleX = if (frameWidth > 0) width.toFloat() / frameWidth else 1.0f
        val scaleY = if (frameHeight > 0) height.toFloat() / frameHeight else 1.0f

        detections.forEach { detection ->
            val box = detection.boundingBox
            val scaledLeft = box.left * scaleX
            val scaledTop = box.top * scaleY
            val scaledRight = box.right * scaleX
            val scaledBottom = box.bottom * scaleY

            canvas.drawRect(scaledLeft, scaledTop, scaledRight, scaledBottom, boxPaint)
            canvas.drawText(
                "${detection.label} ${"%.0f".format(detection.confidence * 100)}%",
                scaledLeft,
                (scaledTop - 8f).coerceAtLeast(32f),
                labelPaint
            )
        }
    }
}
