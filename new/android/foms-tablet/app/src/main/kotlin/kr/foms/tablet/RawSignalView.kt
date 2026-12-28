package kr.foms.tablet

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.Build
import android.view.InputDevice
import android.view.MotionEvent
import android.view.View
import kr.foms.tablet.diag.DiagQueue
import kr.foms.tablet.diag.DiagStroke
import kr.foms.tablet.diag.DiagSummary
import kr.foms.tablet.diag.WinTouch

/**
 * 화면 1 — 원신호 기록 뷰.
 * 닿음(onTouchEvent)과 뜸(onGenericMotionEvent)을 모두 받아, 과거 표본까지 하나씩 풀어 CSV 한 줄씩 적고,
 * 자취를 그린다(필압 0.035 미만 회색, 이상 검정, 뜬 펜은 파란 점).
 */
class RawSignalView(context: Context, private val log: PenLog) : View(context) {

    /** 지금 시험 차례 이름. CSV 의 phase 칸에 들어간다. */
    var phase: String = "없음"

    /** 이 차례에서 닿기 시작한 횟수(획 수). */
    var downCountInPhase: Int = 0
        private set

    // 화면 위 요약에 쓰는 마지막 값
    var lastAction: String = "-"
        private set
    var lastTool: String = "-"
        private set
    var lastPressure: Float = 0f
        private set
    var lastDistance: Float = 0f
        private set

    /** 펜(스타일러스·지우개) 장치를 처음 만났거나 바뀌었을 때 알린다. */
    var onPenDevice: ((InputDevice) -> Unit)? = null
    private var penDeviceId = -1

    // 초당 표본 수 계산용 — 표본 시각(ms)을 돌려 쓰는 칸에 모아 둔다.
    private val times = LongArray(RING)
    private var timeHead = 0
    private var timeCount = 0

    private var trail: Bitmap? = null
    private var trailCanvas: Canvas? = null
    private val lastX = FloatArray(32)
    private val lastY = FloatArray(32)
    private val hasLast = BooleanArray(32)

    private val black = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.BLACK
        strokeWidth = 4f
        style = Paint.Style.FILL_AND_STROKE
    }
    private val gray = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#9E9E9E")
        strokeWidth = 4f
        style = Paint.Style.FILL_AND_STROKE
    }
    private val blue = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#1E88E5")
        style = Paint.Style.FILL
    }

    private val sb = StringBuilder(192)

    // 획 요약(서버 진단용) — 펜 DOWN ~ UP 을 모아 끝날 때 DiagQueue 에 넣는다.
    private val diag = DiagStroke(DiagSummary.devTag(Build.MODEL))
    private var diagPointer = -1

    init {
        setBackgroundColor(Color.WHITE)
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        if (w <= 0 || h <= 0) return
        val old = trail
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bmp)
        if (old != null) canvas.drawBitmap(old, 0f, 0f, null)
        trail = bmp
        trailCanvas = canvas
    }

    override fun onDraw(canvas: Canvas) {
        trail?.let { canvas.drawBitmap(it, 0f, 0f, null) }
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (event.actionMasked == MotionEvent.ACTION_DOWN) {
            // 모아 주지 않고 들어오는 대로 받는다(펜 표본이 뭉치지 않게).
            requestUnbufferedDispatch(event)
        }
        record(event)
        feedDiag(event)
        invalidate()
        return true
    }

    override fun onGenericMotionEvent(event: MotionEvent): Boolean {
        // HOVER_ENTER / HOVER_MOVE / HOVER_EXIT 와 펜 단추 눌림 · 뗌이 여기로 온다.
        record(event)
        invalidate()
        return true
    }

    /** 자취 그림과 마지막 값을 지운다(기록 파일은 PenLog 가 따로 지운다). */
    fun clearTrail() {
        trail?.eraseColor(Color.TRANSPARENT)
        hasLast.fill(false)
        timeCount = 0
        timeHead = 0
        downCountInPhase = 0
        lastAction = "-"
        lastTool = "-"
        lastPressure = 0f
        lastDistance = 0f
        invalidate()
    }

    fun resetPhaseCounter() {
        downCountInPhase = 0
    }

    /** 최근 1초 안의 표본 시각으로 잰 초당 표본 수. 표본이 모자라면 0. */
    fun samplesPerSecond(): Int {
        if (timeCount < 3) return 0
        val newestIdx = (timeHead - 1 + RING) % RING
        val newest = times[newestIdx]
        var n = 0
        var oldest = newest
        var i = newestIdx
        while (n < timeCount) {
            val t = times[i]
            if (newest - t > 1000L) break
            oldest = t
            n++
            i = (i - 1 + RING) % RING
        }
        val span = newest - oldest
        if (n < 3 || span <= 0L) return 0
        return Math.round((n - 1) * 1000f / span)
    }

    private fun record(e: MotionEvent) {
        val masked = e.actionMasked
        val name = actionName(masked)
        val actionPointerId =
            if (masked == MotionEvent.ACTION_POINTER_DOWN || masked == MotionEvent.ACTION_POINTER_UP) {
                e.getPointerId(e.actionIndex)
            } else {
                -1
            }
        val canceled = canceledText(e)
        val hover = masked == MotionEvent.ACTION_HOVER_ENTER ||
            masked == MotionEvent.ACTION_HOVER_MOVE ||
            masked == MotionEvent.ACTION_HOVER_EXIT
        val n = e.pointerCount
        val hs = e.historySize

        if (masked == MotionEvent.ACTION_DOWN) downCountInPhase++
        if (masked == MotionEvent.ACTION_POINTER_DOWN) downCountInPhase++

        for (h in 0 until hs) {
            for (p in 0 until n) {
                writeRow(e, p, h, name, actionPointerId, canceled, hover, true)
            }
        }
        for (p in 0 until n) {
            writeRow(e, p, -1, name, actionPointerId, canceled, hover, false)
        }

        // 요약용 마지막 값은 펜이 있으면 펜, 없으면 첫 손가락 기준.
        var pick = 0
        for (p in 0 until n) {
            val t = e.getToolType(p)
            if (t == MotionEvent.TOOL_TYPE_STYLUS || t == MotionEvent.TOOL_TYPE_ERASER) {
                pick = p
                break
            }
        }
        lastAction = name
        lastTool = toolName(e.getToolType(pick))
        lastPressure = e.getPressure(pick)
        lastDistance = e.getAxisValue(MotionEvent.AXIS_DISTANCE, pick)

        val tool = e.getToolType(pick)
        if ((tool == MotionEvent.TOOL_TYPE_STYLUS || tool == MotionEvent.TOOL_TYPE_ERASER) &&
            e.deviceId != penDeviceId
        ) {
            penDeviceId = e.deviceId
            e.device?.let { onPenDevice?.invoke(it) }
        }

        if (masked == MotionEvent.ACTION_UP || masked == MotionEvent.ACTION_CANCEL) {
            hasLast.fill(false)
        } else if (masked == MotionEvent.ACTION_POINTER_UP) {
            hasLast[e.getPointerId(e.actionIndex) and 31] = false
        }
    }

    private fun writeRow(
        e: MotionEvent,
        p: Int,
        h: Int,
        action: String,
        actionPointerId: Int,
        canceled: String,
        hover: Boolean,
        historical: Boolean,
    ) {
        val cur = h < 0
        val time = if (cur) e.eventTime else e.getHistoricalEventTime(h)
        val x = if (cur) e.getX(p) else e.getHistoricalX(p, h)
        val y = if (cur) e.getY(p) else e.getHistoricalY(p, h)
        val pressure = if (cur) e.getPressure(p) else e.getHistoricalPressure(p, h)
        val size = if (cur) e.getSize(p) else e.getHistoricalSize(p, h)
        val major = if (cur) e.getTouchMajor(p) else e.getHistoricalTouchMajor(p, h)
        val minor = if (cur) e.getTouchMinor(p) else e.getHistoricalTouchMinor(p, h)
        val distance = axis(e, MotionEvent.AXIS_DISTANCE, p, h)
        val tilt = axis(e, MotionEvent.AXIS_TILT, p, h)
        val orientation = if (cur) e.getOrientation(p) else e.getHistoricalOrientation(p, h)
        val pid = e.getPointerId(p)
        val tool = e.getToolType(p)

        sb.setLength(0)
        sb.append(phase.replace(',', ' ')).append(',')
            .append(time).append(',')
            .append(action).append(',')
            .append(actionPointerId).append(',')
            .append(pid).append(',')
            .append(toolName(tool)).append(',')
            .append(x).append(',')
            .append(y).append(',')
            .append(pressure).append(',')
            .append(size).append(',')
            .append(major).append(',')
            .append(minor).append(',')
            .append(distance).append(',')
            .append(tilt).append(',')
            .append(orientation).append(',')
            .append(e.buttonState).append(',')
            .append(canceled).append(',')
            .append(if (historical) 1 else 0)
        log.write(sb)

        if (p == 0) {
            times[timeHead] = time
            timeHead = (timeHead + 1) % RING
            if (timeCount < RING) timeCount++
        }
        plot(x, y, pressure, pid and 31, action, hover)
    }

    private fun plot(x: Float, y: Float, pressure: Float, pid: Int, action: String, hover: Boolean) {
        val c = trailCanvas ?: return
        if (hover) {
            if (action != "HOVER_EXIT") c.drawCircle(x, y, 4f, blue)
            return
        }
        if (action == "BUTTON_PRESS" || action == "BUTTON_RELEASE") return
        val paint = if (pressure < PRESSURE_GRAY) gray else black
        if (hasLast[pid]) {
            c.drawLine(lastX[pid], lastY[pid], x, y, paint)
        }
        c.drawCircle(x, y, 2.5f, paint)
        lastX[pid] = x
        lastY[pid] = y
        hasLast[pid] = true
    }

    /** 닿음 사건 하나를 획 요약에 넣는다. 펜(스타일러스 · 지우개) 한 개의 DOWN ~ UP 이 한 획이다. */
    private fun feedDiag(e: MotionEvent) {
        val masked = e.actionMasked
        if (diagPointer < 0 && (masked == MotionEvent.ACTION_DOWN || masked == MotionEvent.ACTION_POINTER_DOWN)) {
            val i = e.actionIndex
            val t = e.getToolType(i)
            if (t == MotionEvent.TOOL_TYPE_STYLUS || t == MotionEvent.TOOL_TYPE_ERASER) {
                diagPointer = e.getPointerId(i)
                WinTouch.begin(e.eventTime) // 0.3.9
                diag.begin(phase, eraser = t == MotionEvent.TOOL_TYPE_ERASER)
            }
        }
        if (diagPointer < 0) return
        for (p in 0 until e.pointerCount) {
            val finger = e.getToolType(p) == MotionEvent.TOOL_TYPE_FINGER
            for (h in 0 until e.historySize) diag.pointer(finger, e.getHistoricalTouchMajor(p, h))
            diag.pointer(finger, e.getTouchMajor(p))
        }
        val i = e.findPointerIndex(diagPointer)
        // 다른 포인터의 DOWN · UP 에 실린 펜 자리는 같은 점의 되풀이라 넣지 않는다.
        val ownAction = masked == MotionEvent.ACTION_MOVE || e.getPointerId(e.actionIndex) == diagPointer
        if (i >= 0 && ownAction && masked != MotionEvent.ACTION_CANCEL) {
            for (h in 0 until e.historySize) {
                diag.sample(e.getHistoricalEventTime(h), e.getHistoricalX(i, h), e.getHistoricalY(i, h), e.getHistoricalPressure(i, h))
            }
            diag.sample(e.eventTime, e.getX(i), e.getY(i), e.getPressure(i))
        }
        val penUp = (masked == MotionEvent.ACTION_UP || masked == MotionEvent.ACTION_POINTER_UP) &&
            e.getPointerId(e.actionIndex) == diagPointer
        if (penUp || masked == MotionEvent.ACTION_CANCEL || i < 0) {
            val canceled = masked == MotionEvent.ACTION_CANCEL ||
                (Build.VERSION.SDK_INT >= 33 && (e.flags and MotionEvent.FLAG_CANCELED) != 0)
            val endAct = when {
                masked == MotionEvent.ACTION_CANCEL -> "cancel"
                i < 0 -> "lost"
                masked == MotionEvent.ACTION_POINTER_UP -> "pup"
                else -> "up"
            }
            diagPointer = -1
            diag.end(canceled, endAct)?.let { DiagQueue.add(it) }
        }
    }

    private fun axis(e: MotionEvent, axis: Int, p: Int, h: Int): Float =
        if (h < 0) e.getAxisValue(axis, p) else e.getHistoricalAxisValue(axis, p, h)

    private fun canceledText(e: MotionEvent): String =
        if (Build.VERSION.SDK_INT >= 33) {
            if ((e.flags and MotionEvent.FLAG_CANCELED) != 0) "1" else "0"
        } else {
            "na"
        }

    companion object {
        private const val RING = 2048
        const val PRESSURE_GRAY = 0.035f

        fun toolName(t: Int): String = when (t) {
            MotionEvent.TOOL_TYPE_FINGER -> "FINGER"
            MotionEvent.TOOL_TYPE_STYLUS -> "STYLUS"
            MotionEvent.TOOL_TYPE_ERASER -> "ERASER"
            MotionEvent.TOOL_TYPE_MOUSE -> "MOUSE"
            else -> "UNKNOWN"
        }

        fun actionName(masked: Int): String =
            MotionEvent.actionToString(masked).removePrefix("ACTION_")
    }
}
