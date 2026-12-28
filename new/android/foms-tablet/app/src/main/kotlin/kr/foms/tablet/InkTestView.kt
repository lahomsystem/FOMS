package kr.foms.tablet

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.os.Build
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import androidx.ink.authoring.InProgressStrokeId
import androidx.ink.authoring.InProgressStrokesFinishedListener
import androidx.ink.authoring.InProgressStrokesView
import androidx.ink.brush.Brush
import androidx.ink.brush.StockBrushes
import androidx.ink.rendering.android.canvas.CanvasStrokeRenderer
import androidx.ink.strokes.Stroke
import androidx.input.motionprediction.MotionEventPredictor

/**
 * 화면 2 — 젖은 선 시험.
 * 아래: 가짜 도면 그림 + 다 쓴(마른) 선.  위: 투명한 androidx.ink 의 InProgressStrokesView(쓰는 중인 젖은 선).
 * 펜(STYLUS)만 그리고 손가락 · 지우개 · 마우스는 무시한다.
 */
class InkTestView(context: Context) : FrameLayout(context) {

    private val dry = DryLayer(context)
    private val wet = InProgressStrokesView(context)
    private val predictor = MotionEventPredictor.newInstance(this)
    private val brush: Brush = Brush.createWithColorIntArgb(
        StockBrushes.pressurePen(),
        Color.BLACK,
        BRUSH_SIZE_PX,
        BRUSH_EPSILON,
    )
    private var currentStroke: InProgressStrokeId? = null
    private var currentPointerId = -1

    init {
        addView(dry, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        addView(wet, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        wet.addFinishedStrokesListener(object : InProgressStrokesFinishedListener {
            override fun onStrokesFinished(strokes: Map<InProgressStrokeId, Stroke>) {
                // 마른 층에 옮겨 그리고, 같은 차례에 젖은 층에서 뺀다(깜박임 방지).
                dry.addStrokes(strokes.values)
                wet.removeFinishedStrokes(strokes.keys)
            }
        })
        wet.eagerInit()
    }

    /** 그려 둔 선을 모두 지운다. 가짜 그림은 그대로 둔다. */
    fun clearInk() {
        wet.cancelUnfinishedStrokes()
        currentStroke = null
        currentPointerId = -1
        dry.clearStrokes()
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        predictor.record(event)
        val masked = event.actionMasked
        when (masked) {
            MotionEvent.ACTION_DOWN -> {
                if (event.getToolType(0) != MotionEvent.TOOL_TYPE_STYLUS) return false
                requestUnbufferedDispatch(event)
                currentPointerId = event.getPointerId(0)
                currentStroke = wet.startStroke(event, currentPointerId, brush)
            }

            MotionEvent.ACTION_MOVE -> {
                val id = currentStroke ?: return true
                if (isCanceledByPalmRejection(event)) {
                    wet.cancelStroke(id, event)
                    currentStroke = null
                    return true
                }
                val predicted = predictor.predict()
                try {
                    wet.addToStroke(event, currentPointerId, id, predicted)
                } finally {
                    predicted?.recycle()
                }
            }

            MotionEvent.ACTION_UP -> {
                val id = currentStroke ?: return true
                if (isCanceledByPalmRejection(event)) {
                    wet.cancelStroke(id, event)
                } else {
                    wet.finishStroke(event, currentPointerId, id)
                }
                currentStroke = null
            }

            MotionEvent.ACTION_CANCEL -> {
                currentStroke?.let { wet.cancelStroke(it, event) }
                currentStroke = null
            }
        }
        return true
    }

    private fun isCanceledByPalmRejection(e: MotionEvent): Boolean =
        Build.VERSION.SDK_INT >= 33 && (e.flags and MotionEvent.FLAG_CANCELED) != 0

    /** 가짜 도면 그림과 다 쓴 선을 그리는 보통 뷰. */
    private class DryLayer(context: Context) : View(context) {
        private val strokes = ArrayList<Stroke>()
        private val renderer = CanvasStrokeRenderer.create()
        private val identity = Matrix()
        private var background: Bitmap? = null

        override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
            super.onSizeChanged(w, h, oldw, oldh)
            background = if (w > 0 && h > 0) FakeDrawing.create(w, h) else null
        }

        override fun onDraw(canvas: Canvas) {
            background?.let { canvas.drawBitmap(it, 0f, 0f, null) }
            for (s in strokes) renderer.draw(canvas, s, identity)
        }

        fun addStrokes(newStrokes: Collection<Stroke>) {
            strokes.addAll(newStrokes)
            invalidate()
        }

        fun clearStrokes() {
            strokes.clear()
            invalidate()
        }
    }

    companion object {
        private const val BRUSH_SIZE_PX = 6f
        private const val BRUSH_EPSILON = 0.1f
    }
}
