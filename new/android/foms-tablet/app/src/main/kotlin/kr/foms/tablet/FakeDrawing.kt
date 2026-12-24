package kr.foms.tablet

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface

/** 도면처럼 보이는 가짜 그림 — 회색 격자 + 굵은 검정 글자와 치수선. 잉크 층 아래에 깔린다. */
object FakeDrawing {
    fun create(width: Int, height: Int): Bitmap {
        val bmp = Bitmap.createBitmap(width.coerceAtLeast(1), height.coerceAtLeast(1), Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        c.drawColor(Color.WHITE)

        val grid = Paint().apply {
            color = Color.parseColor("#C8C8C8")
            strokeWidth = 2f
        }
        val step = 48f
        var x = 0f
        while (x <= width) {
            c.drawLine(x, 0f, x, height.toFloat(), grid)
            x += step
        }
        var y = 0f
        while (y <= height) {
            c.drawLine(0f, y, width.toFloat(), y, grid)
            y += step
        }

        val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.BLACK
            style = Paint.Style.STROKE
            strokeWidth = 8f
        }
        val left = width * 0.12f
        val top = height * 0.30f
        val right = width * 0.88f
        val bottom = height * 0.82f
        c.drawRect(left, top, right, bottom, line)
        c.drawLine((left + right) / 2, top, (left + right) / 2, bottom, line)
        // 치수선
        line.strokeWidth = 5f
        c.drawLine(left, top - 40f, right, top - 40f, line)
        c.drawLine(left, top - 60f, left, top - 20f, line)
        c.drawLine(right, top - 60f, right, top - 20f, line)

        val text = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.BLACK
            typeface = Typeface.DEFAULT_BOLD
            textSize = (height * 0.11f).coerceIn(40f, 140f)
            textAlign = Paint.Align.CENTER
        }
        c.drawText("거실장 가로 1800", width / 2f, top - 80f, text)
        text.textSize = (height * 0.09f).coerceIn(36f, 120f)
        c.drawText("깊이 450 · 높이 600", (left + right) / 2, (top + bottom) / 2, text)
        text.textSize = (height * 0.07f).coerceIn(30f, 100f)
        c.drawText("좌 문 2짝", (left * 3 + right) / 4, bottom - 30f, text)
        c.drawText("우 서랍 3단", (left + right * 3) / 4, bottom - 30f, text)
        return bmp
    }
}
