package kr.foms.tablet.ink

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Color
import android.os.Build
import android.os.SystemClock
import android.view.MotionEvent
import android.view.ViewGroup
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.ink.authoring.InProgressStrokeId
import androidx.ink.authoring.InProgressStrokesFinishedListener
import androidx.ink.authoring.InProgressStrokesView
import androidx.ink.brush.Brush
import androidx.ink.brush.InputToolType
import androidx.ink.brush.StockBrushes
import androidx.ink.strokes.MutableStrokeInputBatch
import androidx.ink.strokes.Stroke
import androidx.ink.strokes.StrokeInput
import androidx.input.motionprediction.MotionEventPredictor
import kr.foms.tablet.diag.DiagQueue
import kr.foms.tablet.diag.WinTouch
import kr.foms.tablet.diag.DiagSummary
import kr.foms.tablet.diag.PenGap
import kr.foms.tablet.pen.PenGate
import kr.foms.tablet.pen.PenGateStats
import kr.foms.tablet.pen.PenJoin
import kr.foms.tablet.pen.PenSample
import kr.foms.tablet.pen.PenStrokeVerdict
import kr.foms.tablet.pen.PenTool
import kr.foms.tablet.pen.Smoother
import kr.foms.tablet.pen.WetClose
import kr.foms.tablet.rec.Rec
import kr.foms.tablet.rec.RecFormat
import kr.foms.tablet.pen.Stitch
import kr.foms.tablet.pen.Stitcher
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.hypot
import kotlin.math.round

private typealias Summary = Map<String, Any>

/**
 * WebView 를 품고 그 위에 투명한 젖은 선 층(androidx.ink InProgressStrokesView)을 겹친 틀.
 *
 * 길잡이([dispatchTouchEvent]) — BRIDGE.md "앱이 펜을 가로채는 조건":
 * open 이고 lock 이 아니며, 사건에 STYLUS/ERASER 포인터가 있고 그 DOWN 위치가 rect 안이면 앱이 가로챈다.
 * 손가락만 있으면 통째로 WebView. 펜이 떠난 지 0.6초 안의 손가락과 touchMajor 가 큰 손바닥은 버린다.
 * 단, 그림 칸 밖(머리 줄 단추)에 새로 닿은 펜 · 손가락은 손바닥이 남아 있어도 따로 WebView 로 보낸다(0.4.4, [sideTouch]).
 * 가로챈 묶음은 WebView 로 안 보낸다(이미 WebView 가 받던 중이면 ACTION_CANCEL 하나만).
 *
 * pen · marker: PenGate 를 통과한 점만 젖은 선으로 그리고, 획 잇기([Stitcher]) 기다림이 끝나면 stroke 로 보낸다.
 * arrow · eraser · text: PenGate 를 통과한 점을 feed 로 넘긴다(젖은 선 없음).
 *
 * 한 조각 = PenGate 한 획. 펜을 대고 있는 채 힘이 빠졌다 다시 누르면 PenGate 가 획을 끊는다(12-17).
 * 그러면 한 포인터 DOWN~UP 안에서 앞 조각을 UP 때처럼 닫아 보내고 새 조각을 연다([cutSegment]).
 * PenGate 값은 웹이 open 에 보낸 gate(BRIDGE.md, 0.3.8+)이고, 없으면 앱 기본값이다.
 *
 * 이어 붙이기(0.4.0, [PenJoin]): 기기가 펜을 누른 채 UP 을 보내 끊긴 조각이 gate.stitch_ms · stitch_px 안에
 * 다시 닿으면, 확정을 건너뛰고 앞 획 마지막으로 그린 점에서 시작하는 새 stroke 로 그린다(앞 획은 이미 보냈다).
 */
@SuppressLint("ViewConstructor")
class InkOverlay(
    context: Context,
    private val webView: WebView,
    private val bridge: InkBridge,
) : FrameLayout(context), InkBridge.Listener {

    private val wet = InProgressStrokesView(context)
    private val predictor = MotionEventPredictor.newInstance(this)
    private var gate = PenGate()
    private val stitcher = Stitcher()
    private val join = PenJoin()
    private val smoother = Smoother()
    private val palmMajorPx = PALM_MAJOR_MM / 25.4f * resources.displayMetrics.xdpi

    // ── 길잡이 ──
    private enum class Route { WEB, DROP, INK }

    private var route = Route.WEB
    private var penPointer = -1
    private var lastPenUpMs = Long.MIN_VALUE / 2

    /** 앱이 붙든 묶음 가운데 웹 단추로 따로 넘기는 포인터(-1 = 없음)와 그 닿은 때. */
    private var sidePointer = -1
    private var sideDownMs = 0L

    // ── 지금 열린 조각(펜 DOWN ~ UP) ──
    private var segTool: InkTool? = null
    private var segBrush: Brush? = null
    private var segAlive = false
    private var segWet: InProgressStrokeId? = null
    private var segWetStartMs = 0L
    private var segLastWet: PenSample? = null
    private var segLastAdded: StrokeInput? = null
    private var segBuffered: PenSample? = null
    private var segEnd: PenSample? = null
    private var segFeedDown = false
    private val segPts = ArrayList<FloatArray>()
    private var segN = 0
    private var segPmax = 0f
    private var segFirstMs = 0L
    private var segLastMs = 0L
    // 작게 쓴 획과 뜬 펜 가짜를 가르려고 재는 값(12-14 운영: 버린 21획이 필압으로는 둘을 못 가름)
    private var segLen = 0f
    private var segPalm = 0
    private var segPrevX = 0f
    private var segPrevY = 0f
    private var segMinX = 0f
    private var segMaxX = 0f
    private var segMinY = 0f
    private var segMaxY = 0f
    private var segGapMs = -1L
    // 0.4.0: 앞 펜 UP 뒤 ms(-1 = 앞 UP 이 없었거나 펜을 댄 채 끊긴 조각) · 앞 획 마지막 그린 점에서 첫 표본까지 px · 이어 붙였나
    private var segUpMs = -1L
    private var segJump = -1f
    private var segStitched = false
    // 0.4.1: 앞 펜 UP 뒤 이번 DOWN 까지 HOVER 신호 기록(PenGap — hv · hvx · hvf · hvl)
    private var segHover: Map<String, Any> = emptyMap()
    private var segStats = PenGateStats()

    // ── 잇기를 기다리는 획 ──
    private val heldPts = ArrayList<FloatArray>()
    private val heldWet = ArrayList<InProgressStrokeId>()
    private val heldDiag = ArrayList<Summary>()

    // ── 보냈고 ack 를 기다리는 획 ──
    private class Sent(val wet: List<InProgressStrokeId>, val diag: List<Summary>, val timeout: Runnable)

    private val awaiting = HashMap<Long, Sent>()
    private var nextId = 1L
    private val removeWhenFinished = HashSet<InProgressStrokeId>()

    private val scratchInput = StrokeInput()
    private val batch = MutableStrokeInputBatch()

    /** 예측 점만 넣을 때 실제 점 자리에 주는 빈 묶음. 아무것도 넣지 않고 계속 다시 쓴다. */
    private val emptyBatch = MutableStrokeInputBatch()
    private val dueRunnable = Runnable { checkDue() }

    init {
        addView(webView, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        wet.isClickable = false
        wet.isFocusable = false
        addView(wet, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        wet.addFinishedStrokesListener(object : InProgressStrokesFinishedListener {
            override fun onStrokesFinished(strokes: Map<InProgressStrokeId, Stroke>) {
                // ack 가 먼저 와서 지우라고 한 선이 이제야 끝났으면 바로 뺀다. 나머지는 ack 까지 그대로 둔다.
                val now = strokes.keys.filterTo(HashSet()) { it in removeWhenFinished }
                if (now.isNotEmpty()) {
                    wet.removeFinishedStrokes(now)
                    removeWhenFinished.removeAll(now)
                }
            }
        })
        bridge.listener = this
    }

    /** 숨은 메뉴 등에서 잉크 층을 미리 데운다. */
    fun warmUp() = wet.eagerInit()

    // ── 길잡이 ───────────────────────────────────────────────────────────────

    override fun dispatchTouchEvent(ev: MotionEvent): Boolean {
        when (ev.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                penPointer = -1
                sidePointer = -1
                route = firstRoute(ev)
                Rec.mark(RecFormat.MK_ROUTE, route.ordinal, ev.getToolType(0))
            }
            MotionEvent.ACTION_POINTER_DOWN -> if (route != Route.INK && canInk(ev, ev.actionIndex)) {
                if (route == Route.WEB) cancelWeb(ev)
                route = Route.INK
                Rec.mark(RecFormat.MK_ROUTE, route.ordinal, ev.getToolType(ev.actionIndex))
            }
        }
        val handled = when (route) {
            Route.WEB -> super.dispatchTouchEvent(ev)
            Route.DROP -> {
                sideTouch(ev)
                true
            }
            Route.INK -> {
                sideTouch(ev)
                handleInk(ev)
                true
            }
        }
        val m = ev.actionMasked
        if (m == MotionEvent.ACTION_UP || m == MotionEvent.ACTION_CANCEL) route = Route.WEB
        return handled
    }

    private fun firstRoute(ev: MotionEvent): Route {
        if (!bridge.capturing) return Route.WEB
        if (isPen(ev.getToolType(0))) return if (insideRect(ev, 0)) Route.INK else Route.WEB
        if (ev.getToolType(0) == MotionEvent.TOOL_TYPE_FINGER) {
            if (isPalm(ev, 0)) return Route.DROP
            if (insideRect(ev, 0) && ev.eventTime - lastPenUpMs < FINGER_AFTER_PEN_MS) return Route.DROP
        }
        return Route.WEB
    }

    private fun isPalm(ev: MotionEvent, index: Int): Boolean =
        ev.getToolType(index) == MotionEvent.TOOL_TYPE_FINGER && ev.getTouchMajor(index) > palmMajorPx

    /**
     * 손바닥이 남아 있는 동안 머리 줄 단추를 누르면 그 포인터만 떼어 WebView 에 한 손 누름으로 보낸다.
     * 예전에는 손을 다 뗄 때까지 모든 누름을 버려, 필기 뒤 [저장] · [닫기] · [내 기록 쓰기]가 가끔 안 눌렸다(2026-12-31).
     */
    private fun sideTouch(ev: MotionEvent) {
        val m = ev.actionMasked
        val i = ev.actionIndex
        if (m == MotionEvent.ACTION_POINTER_DOWN) {
            if (sidePointer >= 0) {
                if (canInk(ev, i)) endSide(ev, MotionEvent.ACTION_CANCEL)
                return
            }
            val onDrawing = bridge.capturing && insideRect(ev, i)
            if (passToWeb(penPointer >= 0, onDrawing, isPalm(ev, i))) {
                sidePointer = ev.getPointerId(i)
                sideDownMs = ev.eventTime
                sendSide(ev, i, MotionEvent.ACTION_DOWN)
            }
            return
        }
        if (sidePointer < 0) return
        val at = ev.findPointerIndex(sidePointer)
        val lifted = (m == MotionEvent.ACTION_UP || m == MotionEvent.ACTION_POINTER_UP) && i == at
        when {
            at < 0 -> sidePointer = -1
            m == MotionEvent.ACTION_CANCEL -> endSide(ev, MotionEvent.ACTION_CANCEL)
            lifted -> {
                val canceled = Build.VERSION.SDK_INT >= 33 && (ev.flags and MotionEvent.FLAG_CANCELED) != 0
                endSide(ev, if (canceled) MotionEvent.ACTION_CANCEL else MotionEvent.ACTION_UP)
            }
            m == MotionEvent.ACTION_MOVE -> sendSide(ev, at, MotionEvent.ACTION_MOVE)
        }
    }

    private fun endSide(ev: MotionEvent, action: Int) {
        val at = ev.findPointerIndex(sidePointer)
        if (at >= 0) sendSide(ev, at, action)
        sidePointer = -1
    }

    private fun sendSide(ev: MotionEvent, index: Int, action: Int) {
        val props = MotionEvent.PointerProperties().also { ev.getPointerProperties(index, it) }
        val coords = MotionEvent.PointerCoords().also { ev.getPointerCoords(index, it) }
        val one = MotionEvent.obtain(
            sideDownMs, ev.eventTime, action, 1, arrayOf(props), arrayOf(coords),
            ev.metaState, ev.buttonState, ev.xPrecision, ev.yPrecision, ev.deviceId, ev.edgeFlags, ev.source, 0,
        )
        super.dispatchTouchEvent(one)
        one.recycle()
    }

    private fun canInk(ev: MotionEvent, index: Int): Boolean =
        bridge.capturing && isPen(ev.getToolType(index)) && insideRect(ev, index)

    private fun isPen(toolType: Int): Boolean =
        toolType == MotionEvent.TOOL_TYPE_STYLUS || toolType == MotionEvent.TOOL_TYPE_ERASER

    private fun insideRect(ev: MotionEvent, index: Int): Boolean {
        return penInside(bridge.rect, bridge.clip, cssX(ev.getX(index)), cssY(ev.getY(index)))
    }

    private fun cancelWeb(ev: MotionEvent) {
        val c = MotionEvent.obtain(ev)
        c.action = MotionEvent.ACTION_CANCEL
        super.dispatchTouchEvent(c)
        c.recycle()
    }

    // ── 좌표: 이 틀 안 px → WebView 안 CSS px → 기록 좌표 ─────────────────────────

    private fun cssX(viewX: Float): Float = (viewX - webView.left) / bridge.dpr
    private fun cssY(viewY: Float): Float = (viewY - webView.top) / bridge.dpr

    private fun recordPoint(viewX: Float, viewY: Float): FloatArray {
        val r = bridge.rect!!
        val x = ((cssX(viewX) - r.x) / r.w * bridge.baseW).coerceIn(0f, bridge.baseW)
        val y = ((cssY(viewY) - r.y) / r.h * bridge.baseH).coerceIn(0f, bridge.baseH)
        return floatArrayOf(round1(x), round1(y))
    }

    // ── 가로챈 묶음 ──────────────────────────────────────────────────────────────

    private fun handleInk(ev: MotionEvent) {
        predictor.record(ev)
        when (ev.actionMasked) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> {
                val i = ev.actionIndex
                if (penPointer < 0 && canInk(ev, i)) startSegment(ev, i)
                else if (penPointer >= 0 && !isPen(ev.getToolType(i))) segPalm++
            }
            MotionEvent.ACTION_MOVE -> {
                val i = if (penPointer >= 0) ev.findPointerIndex(penPointer) else -1
                if (i < 0) {
                    if (penPointer >= 0) Rec.mark(RecFormat.MK_PEN_LOST, penPointer, ev.pointerCount)
                    return
                }
                for (h in 0 until ev.historySize) {
                    takeSample(sampleOf(ev, i, ev.getHistoricalEventTime(h), ev.getHistoricalX(i, h), ev.getHistoricalY(i, h), ev.getHistoricalPressure(i, h)))
                }
                takeSample(sampleOf(ev, i, ev.eventTime, ev.getX(i), ev.getY(i), ev.getPressure(i)))
                drawPrediction()
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_POINTER_UP -> {
                val i = ev.actionIndex
                if (penPointer < 0 || ev.getPointerId(i) != penPointer) return
                if (Build.VERSION.SDK_INT >= 33 && (ev.flags and MotionEvent.FLAG_CANCELED) != 0) {
                    cancelSegment(ev.eventTime)
                } else {
                    takeSample(sampleOf(ev, i, ev.eventTime, ev.getX(i), ev.getY(i), ev.getPressure(i)))
                    finishSegment(ev.eventTime)
                }
            }
            MotionEvent.ACTION_CANCEL -> if (penPointer >= 0) cancelSegment(ev.eventTime)
        }
    }

    private fun sampleOf(ev: MotionEvent, i: Int, t: Long, x: Float, y: Float, p: Float): PenSample =
        PenSample(t, x, y, p, if (ev.getToolType(i) == MotionEvent.TOOL_TYPE_ERASER) PenTool.ERASER else PenTool.STYLUS)

    private fun startSegment(ev: MotionEvent, i: Int) {
        requestUnbufferedDispatch(ev)
        penPointer = ev.getPointerId(i)
        // 웹이 다른 값을 보냈으면 펜을 새로 대는 이때 바꾼다(획 도중에는 안 바꾼다).
        if (gate.config != bridge.gateConfig) gate = PenGate(bridge.gateConfig)
        val tool = bridge.tool
        val x = ev.getX(i)
        val y = ev.getY(i)
        openSegment(tool, ev.eventTime, x, y, afterUp = true)
        // 0.4.0 이어 붙이기: 앞 선에 이어지는 조각은 확정 문턱을 건너뛴다(PenGate 규칙 6)
        if (tool.draws && join.canJoin(ev.eventTime, x, y, tool, gate.config.stitchMs, gate.config.stitchPx)) {
            segStitched = true
            gate.continueLine()
            Rec.mark(RecFormat.MK_JOIN, (segJump * 10f).toInt(), segUpMs.toInt())
        }
        WinTouch.begin(ev.eventTime) // 0.3.9: 펜을 댄 동안 창 전체에 닿은 포인터
        segPalm = (0 until ev.pointerCount).count { it != i && !isPen(ev.getToolType(it)) }
        if (tool.draws) {
            if (stitcher.onDown(ev.eventTime, x, y)) sendHeld()
        } else if (stitcher.flush()) {
            sendHeld()
        }
        takeSample(sampleOf(ev, i, ev.eventTime, x, y, ev.getPressure(i)))
    }

    /**
     * 조각 상태를 비우고 새로 연다(펜 DOWN, 또는 PenGate 가 획을 끊었을 때). ([x], [y]) 는 첫 표본 자리.
     * [afterUp] = 펜을 새로 댔다(끊긴 조각이 아니다) — 그때만 앞 펜 UP 뒤 ms 를 잰다.
     */
    private fun openSegment(tool: InkTool, startMs: Long, x: Float, y: Float, afterUp: Boolean) {
        segTool = tool
        segBrush = if (tool.draws) brushFor(tool) else null
        segAlive = false
        segWet = null
        segLastWet = null
        segLastAdded = null
        segBuffered = null
        segEnd = null
        segFeedDown = false
        segPts.clear()
        smoother.reset()
        segN = 0
        segPmax = 0f
        segFirstMs = startMs
        segLastMs = startMs
        segLen = 0f
        segPalm = 0
        segGapMs = if (lastPenUpMs > 0) startMs - lastPenUpMs else -1L
        segUpMs = if (afterUp) join.upGapMs(startMs) else -1L
        segJump = join.jumpPx(x, y)
        segStitched = false
        segHover = if (afterUp) PenGap.down(startMs) else emptyMap()
        segStats = gate.stats()
        Rec.mark(RecFormat.MK_SEG_START, if (afterUp) 1 else 0, if (segGapMs < 0) -1 else minOf(segGapMs, 600000L).toInt())
    }

    /** 표본 하나를 PenGate 에 넣고, 그려도 된다고 한 점을 젖은 선 · feed 로 보낸다. */
    private fun takeSample(s: PenSample) {
        var tool = segTool ?: return
        val out = gate.accept(s)
        if (gate.lastCut != null && cutSegment(tool, s)) tool = segTool ?: return
        if (segN == 0) {
            segMinX = s.x; segMaxX = s.x; segMinY = s.y; segMaxY = s.y
        } else {
            segLen += hypot(s.x - segPrevX, s.y - segPrevY)
            segMinX = minOf(segMinX, s.x); segMaxX = maxOf(segMaxX, s.x)
            segMinY = minOf(segMinY, s.y); segMaxY = maxOf(segMaxY, s.y)
        }
        segPrevX = s.x
        segPrevY = s.y
        segN++
        if (s.pressure > segPmax) segPmax = s.pressure
        segLastMs = s.tMs
        if (out.isEmpty()) return
        if (!segAlive) {
            segAlive = true
            Rec.mark(RecFormat.MK_ALIVE, segN, (s.pressure * 1000f).toInt())
            val anchor = if (segStitched) join.end else null
            if (anchor != null) {
                // 이어 붙인 조각은 앞 획 마지막으로 그린 점에서 시작한다(틈 없이). 다듬기 창에도 넣어 첫 점들이 그 점에서 부드럽게 이어진다.
                val f = out.first()
                drawPoint(smoother.add(PenSample(f.tMs, anchor.first, anchor.second, f.pressure, f.tool)))
            } else if (tool.draws && stitcher.onAlive()) {
                // 앞 획 끝에서 이어 그린다(웹도 앞 획 점 뒤에 이 점들을 이어 붙인다).
                val (ex, ey) = stitcher.heldEndXY
                segBuffered = PenSample(out.first().tMs, ex, ey, out.first().pressure, out.first().tool)
            }
        }
        for (p in out) {
            if (tool.draws) {
                drawPoint(smoother.add(p))
            } else {
                segEnd = p
                sendFeed(if (segFeedDown) "move" else "down", p)
                segFeedDown = true
            }
        }
    }

    /** 다듬은 점 하나를 기록 좌표와 젖은 선에 같이 넣는다(저장 · PC 화면 = 젖은 선). */
    private fun drawPoint(p: PenSample) {
        segEnd = p
        segPts += recordPoint(p.x, p.y)
        pushWet(p)
    }

    /** 젖은 선에 점 하나를 넣는다. 마지막 점은 finishStroke 에 쓰려고 하나 늦게 넣는다. */
    private fun pushWet(p: PenSample) {
        val prev = segBuffered
        segBuffered = p
        if (prev == null) return
        val brush = segBrush ?: return
        val id = segWet
        if (id == null) {
            segWetStartMs = prev.tMs
            val input = inputOf(prev)
            segWet = try {
                wet.startStroke(input, brush)
            } catch (e: IllegalArgumentException) {
                null
            }
            segLastAdded = input
            return
        }
        if (!acceptable(p = prev)) return
        batch.clear()
        try {
            batch.add(inputOf(prev))
            wet.addToStroke(batch, id)
            segLastAdded = inputOf(prev)
        } catch (e: IllegalArgumentException) {
            // 잉크가 받지 않는 점(겹침 · 시간 거꾸로)은 건너뛴다. 기록 좌표에는 남아 있다.
        }
    }

    /** 잉크는 같은 자리 · 거꾸로 간 시간을 받지 않는다. */
    private fun acceptable(p: PenSample): Boolean {
        val last = segLastAdded ?: return true
        val t = (p.tMs - segWetStartMs).coerceAtLeast(0L)
        if (t < last.elapsedTimeMillis) return false
        return !(p.x == last.x && p.y == last.y)
    }

    /** 끝 점 — 앞 점과 같으면 잉크가 거절해 젖은 선이 지워졌다(깜빡임). WetClose 가 살짝 밀어 늘 받게 한다. */
    private fun closingInput(last: PenSample, prev: StrokeInput?): StrokeInput {
        val t = (last.tMs - segWetStartMs).coerceAtLeast(0L)
        val c = WetClose.closing(
            WetClose.Pt(last.x, last.y, t),
            prev?.let { WetClose.Pt(it.x, it.y, it.elapsedTimeMillis) },
        )
        return StrokeInput().apply { update(c.x, c.y, c.tMs, InputToolType.STYLUS) }
    }

    private fun inputOf(p: PenSample): StrokeInput = StrokeInput().apply {
        update(p.x, p.y, (p.tMs - segWetStartMs).coerceAtLeast(0L), InputToolType.STYLUS)
    }

    private fun drawPrediction() {
        val id = segWet ?: return
        val last = segLastAdded ?: return
        val predicted = predictor.predict() ?: return
        try {
            val i = predicted.findPointerIndex(penPointer)
            if (i < 0) return
            batch.clear()
            var lastT = last.elapsedTimeMillis
            var lx = last.x
            var ly = last.y
            fun add(t: Long, x: Float, y: Float) {
                val et = (t - segWetStartMs).coerceAtLeast(lastT)
                if (x == lx && y == ly) return
                scratchInput.update(x, y, et, InputToolType.STYLUS)
                batch.add(scratchInput)
                lastT = et
                lx = x
                ly = y
            }
            for (h in 0 until predicted.historySize) add(predicted.getHistoricalEventTime(h), predicted.getHistoricalX(i, h), predicted.getHistoricalY(i, h))
            add(predicted.eventTime, predicted.getX(i), predicted.getY(i))
            if (!batch.isEmpty()) wet.addToStroke(emptyBatch, id, batch)
        } catch (e: IllegalArgumentException) {
            // 예측은 보조일 뿐이라 못 넣으면 버린다.
        } finally {
            predicted.recycle()
        }
    }

    /**
     * PenGate 가 획을 끊었다(펜을 대고 있는 채 힘이 빠졌다 다시 누름, 12-17). 앞 조각은 마지막으로 그린 점에서
     * UP 때와 같은 길로 닫아 보내고(젖은 선 끝내기 · stroke 또는 feed up · 요약 한 줄), 새 조각을 연다.
     * 새 표본 [s] 는 이미 새 획으로 PenGate 에 들어갔다. 돌려주는 값: 새 조각을 열었는가.
     *
     * text 는 끊지 않는다 — 웹은 펜을 뗀 자리에 글자 상자를 연다(pointerup). 끊으면 상자가 두 번 열린다.
     * 그래서 글자는 한 동작 그대로 두고, 앞 획 판정만 버린다.
     */
    private fun cutSegment(tool: InkTool, s: PenSample): Boolean {
        if (tool.name == "text") return false
        Rec.mark(RecFormat.MK_CUT, segN, (s.pressure * 1000f).toInt())
        if (tool.draws) {
            saveDrawn(tool, segLastMs, cut = true)
            // 끊은 앞 획은 기다리지 않고 바로 보낸다 — 획 잇기가 켜져 있어도 새 조각이 도로 붙지 않게.
            stitcher.flush()
            sendHeld()
        } else {
            segEnd?.let { sendFeed("up", it) }
            Rec.mark(RecFormat.MK_SAVE, segN, 5)
            DiagQueue.add(summary(true, false, cut = true))
        }
        segWet = null
        lastPenUpMs = segLastMs
        if (!tool.draws) join.notSaved()
        openSegment(tool, s.tMs, s.x, s.y, afterUp = false)
        if (tool.draws) stitcher.onDown(s.tMs, s.x, s.y)
        return true
    }

    /** 저장으로 끝난 pen · marker 조각: 젖은 선을 끝내고 보낼 획(held)에 넣는다. 돌려주는 값: 앞 획에 이어졌는가. */
    private fun saveDrawn(tool: InkTool, endMs: Long, cut: Boolean = false): Boolean {
        smoother.drain().forEach(::drawPoint)
        finishWet()
        val end = checkNotNull(segEnd)
        join.saved(end.x, end.y, tool)
        val joined = stitcher.onSaved(end.x, end.y, endMs)
        Rec.mark(RecFormat.MK_SAVE, segN, (if (cut) 1 else 0) or (if (joined) 2 else 0))
        if (!joined) dropHeldIfAny()
        heldPts += segPts
        segWet?.let { heldWet += it }
        heldDiag += summary(true, joined, cut = cut)
        return joined
    }

    private fun finishSegment(upMs: Long) {
        val tool = segTool
        val verdict = gate.finish()
        lastPenUpMs = upMs
        join.up(upMs)
        PenGap.up(upMs)
        penPointer = -1
        segTool = null
        if (tool == null) return
        if (!tool.draws || verdict !is PenStrokeVerdict.Save) join.notSaved()
        if (verdict is PenStrokeVerdict.Save) {
            if (tool.draws) {
                saveDrawn(tool, upMs)
                if (Stitch.ENABLED) {
                    scheduleDue()
                } else {
                    stitcher.flush()
                    sendHeld()
                }
            } else {
                segEnd?.let { sendFeed("up", it) }
                Rec.mark(RecFormat.MK_SAVE, segN, 4)
                DiagQueue.add(summary(true, false))
            }
        } else {
            Rec.mark(RecFormat.MK_DROP, segN, (segPmax * 1000f).toInt())
            if (tool.draws) stitcher.onDropped() else if (segFeedDown) segEnd?.let { sendFeed("up", it) }
            DiagQueue.add(summary(false, false))
            checkDue()
        }
        segWet = null
    }

    private fun finishWet() {
        val id = segWet
        val last = segBuffered
        if (id == null || last == null) {
            // 점이 하나뿐이라 아직 선을 열지 않았다 — 한 점으로 열고 바로 닫는다.
            val brush = segBrush ?: return
            if (last == null) return
            segWetStartMs = last.tMs
            try {
                val start = inputOf(last)
                val sid = wet.startStroke(start, brush)
                segWet = sid
                wet.finishStroke(closingInput(last, start), sid)
            } catch (e: IllegalArgumentException) {
                segWet?.let { wet.cancelStroke(it, null) } // 반쯤 연 선이 화면에 남지 않게
                segWet = null
            }
            return
        }
        try {
            wet.finishStroke(closingInput(last, segLastAdded), id)
        } catch (e: IllegalArgumentException) {
            wet.cancelStroke(id, null)
            segWet = null
        }
    }

    private fun cancelSegment(nowMs: Long) {
        val tool = segTool
        gate.cancel()
        penPointer = -1
        segTool = null
        lastPenUpMs = nowMs
        join.up(nowMs)
        PenGap.up(nowMs)
        join.notSaved()
        segWet?.let { wet.cancelStroke(it, null) }
        segWet = null
        if (tool == null) return
        Rec.mark(RecFormat.MK_CANCEL, segN, minOf(maxOf(nowMs - segFirstMs, 0L), Int.MAX_VALUE.toLong()).toInt())
        if (tool.draws) stitcher.onDropped() else if (segFeedDown) segEnd?.let { sendFeed("up", it) }
        DiagQueue.add(summary(false, false, canceled = true))
        checkDue()
    }

    /** 이어지지 않은 새 조각이 저장되는데 아직 보내지 못한 앞 획이 남았다면(드문 경우) 먼저 보낸다. */
    private fun dropHeldIfAny() {
        if (heldPts.isNotEmpty() || heldWet.isNotEmpty()) sendHeldData()
    }

    // ── 잇기 기다림 · 보내기 · ack ─────────────────────────────────────────────────

    private fun scheduleDue() {
        removeCallbacks(dueRunnable)
        postDelayed(dueRunnable, Stitch.STITCH_MS + 1)
    }

    private fun checkDue() {
        if (stitcher.due(SystemClock.uptimeMillis(), segmentOpen = segTool != null)) {
            sendHeld()
        } else if (stitcher.hasHeld) {
            scheduleDue()
        }
    }

    /** Stitcher 가 보내라고 한 앞 획을 보낸다. */
    private fun sendHeld() = sendHeldData()

    private fun sendHeldData() {
        if (heldPts.isEmpty()) {
            removeWet(heldWet.toList())
            heldWet.clear()
            heldDiag.forEach { DiagQueue.add(it) }
            heldDiag.clear()
            return
        }
        val id = nextId++
        val pts = JSONArray()
        for (p in heldPts) pts.put(JSONArray().put(p[0].toDouble()).put(p[1].toDouble()))
        bridge.send(JSONObject().put("t", "stroke").put("id", id).put("pts", pts))
        Rec.mark(RecFormat.MK_SEND, id.toInt(), heldPts.size)
        val timeout = Runnable { onAckTimeout(id) }
        awaiting[id] = Sent(heldWet.toList(), heldDiag.toList(), timeout)
        postDelayed(timeout, ACK_TIMEOUT_MS)
        heldPts.clear()
        heldWet.clear()
        heldDiag.clear()
    }

    override fun onAck(id: Long) {
        val s = awaiting.remove(id) ?: return
        Rec.mark(RecFormat.MK_ACK, id.toInt(), 1)
        removeCallbacks(s.timeout)
        removeWet(s.wet)
        s.diag.forEach { DiagQueue.add(it) }
    }

    private fun onAckTimeout(id: Long) {
        val s = awaiting.remove(id) ?: return
        Rec.mark(RecFormat.MK_ACK, id.toInt(), 0)
        removeWet(s.wet)
        s.diag.forEach { DiagQueue.add(it + ("ack" to 0)) }
    }

    private fun removeWet(ids: List<InProgressStrokeId>) {
        if (ids.isEmpty()) return
        val finished = wet.getFinishedStrokes().keys
        val now = ids.filterTo(HashSet()) { it in finished }
        if (now.isNotEmpty()) wet.removeFinishedStrokes(now)
        removeWhenFinished += ids.filterNot { it in now }
    }

    override fun onToolChanged() {
        if (stitcher.flush()) sendHeld()
    }

    override fun onLockChanged(on: Boolean) {
        if (on && stitcher.flush()) sendHeld()
    }

    override fun onClosed() {
        removeCallbacks(dueRunnable)
        if (segTool != null) {
            Rec.mark(RecFormat.MK_OPEN_CLEARED, segN, penPointer)
            gate.cancel()
            segTool = null
        }
        penPointer = -1
        segWet = null
        stitcher.flush()
        join.clear()
        heldPts.clear()
        heldWet.clear()
        heldDiag.forEach { DiagQueue.add(it) }
        heldDiag.clear()
        for (s in awaiting.values) {
            removeCallbacks(s.timeout)
            s.diag.forEach { DiagQueue.add(it + ("ack" to 0)) }
        }
        awaiting.clear()
        removeWhenFinished.clear()
        wet.cancelUnfinishedStrokes()
        wet.getFinishedStrokes().keys.takeIf { it.isNotEmpty() }?.let { wet.removeFinishedStrokes(it.toSet()) }
    }

    private fun sendFeed(kind: String, p: PenSample) {
        bridge.send(
            JSONObject().put("t", "feed").put("kind", kind)
                .put("x", round1(cssX(p.x)).toDouble()).put("y", round1(cssY(p.y)).toDouble()),
        )
    }

    // ── 붓 · 요약 ────────────────────────────────────────────────────────────────

    /**
     * 굵기가 고른 둥근 붓: StockBrushes.marker() = "simple, circular fixed-width brush"(ink-brush 1.0.0
     * StockBrushes.kt 118 · 126~131줄 — 끝 모양 기본 원, 필압 반응 없음, 예측 점 흐림만 있음).
     * 굵기 px = width × (rect.w × dpr ÷ base_w).
     */
    private fun brushFor(tool: InkTool): Brush {
        val r = bridge.rect!!
        val size = (tool.width * (r.w * bridge.dpr / bridge.baseW)).coerceAtLeast(MIN_SIZE_PX)
        val a = (tool.alpha * 255f).toInt().coerceIn(0, 255)
        val color = Color.argb(a, Color.red(tool.color), Color.green(tool.color), Color.blue(tool.color))
        return Brush.createWithColorIntArgb(StockBrushes.marker(), color, size, BRUSH_EPSILON)
    }

    private fun summary(saved: Boolean, joined: Boolean, canceled: Boolean = false, cut: Boolean = false): Summary {
        val st = gate.stats()
        return DiagSummary.app(
            saved = saved,
            n = segN,
            ms = segLastMs - segFirstMs,
            pmax = segPmax,
            tail = st.droppedTailSamples - segStats.droppedTailSamples,
            tailPx = st.droppedTailLengthPx - segStats.droppedTailLengthPx,
            held = st.revivedPendingSamples - segStats.revivedPendingSamples,
            joined = joined,
            lenPx = segLen,
            boxPx = maxOf(segMaxX - segMinX, segMaxY - segMinY),
            gapMs = segGapMs,
            model = MODEL_TAG,
            canceled = canceled,
            palm = segPalm,
            cut = cut,
            upMs = segUpMs,
            jumpPx = segJump,
            stitched = segStitched,
        ) + WinTouch.fields() + segHover
    }

    private fun round1(v: Float): Float = round(v * 10f) / 10f

    private companion object {
        val MODEL_TAG: String = DiagSummary.devTag(android.os.Build.MODEL)
        const val FINGER_AFTER_PEN_MS = 600L
        /** 손바닥으로 볼 닿은 면 긴 지름(mm). 기기에서 맞춰 볼 값. */
        const val PALM_MAJOR_MM = 20f
        const val ACK_TIMEOUT_MS = 1000L
        const val BRUSH_EPSILON = 0.1f
        const val MIN_SIZE_PX = 0.5f
    }
}
