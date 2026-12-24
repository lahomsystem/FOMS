package kr.foms.tablet.rec

import java.util.Locale
import kr.foms.tablet.pen.PenGate
import kr.foms.tablet.pen.PenGateConfig
import kr.foms.tablet.pen.PenJoin
import kr.foms.tablet.pen.PenSample
import kr.foms.tablet.pen.PenStrokeVerdict
import kr.foms.tablet.pen.PenTool
import kr.foms.tablet.pen.Smoother
import kr.foms.tablet.pen.Stitch
import kr.foms.tablet.pen.Stitcher

/*
 * 펜 점 단위 녹화(H/E/P/M 줄)를 JVM 에서 다시 돌려 앱의 판단(M 줄)을 맞춰 보는 모의 장치.
 * 시험 소스에만 둔다 — 앱 본 코드는 건드리지 않는다.
 *
 * 한계(정직하게): InkOverlay 는 FrameLayout · WebView · InProgressStrokesView 에 묶여 JVM 에서 만들 수 없다.
 * 그래서 [ReplaySim] 은 InkOverlay 의 판단 순서(startSegment · openSegment · takeSample · cutSegment ·
 * saveDrawn · finishSegment · cancelSegment · onClosed)를 손으로 똑같이 옮겼고, 판단에 쓰는 PenGate · PenJoin ·
 * Stitcher · Smoother 는 앱 본 코드 그대로 쓴다. InkOverlay 가 바뀌면 이 파일도 같이 고쳐야 한다.
 * 줄 대 줄로 똑같이 만들려면 InkOverlay 의 판단 부분(조각 상태)을 안드로이드를 모르는 클래스로 빼야 한다.
 */

// ── 기록 줄 읽기 ─────────────────────────────────────────────────────────────

class PSample(
    val hi: Int,
    val t: Long,
    val pid: Int,
    val tool: Int,
    val x: Float,
    val y: Float,
    val p: Float,
    val dist: Int,
    val tilt: Int,
    val rawX: Int,
    val rawY: Int,
)

class PEvent(
    val seq: Long,
    val layer: Int,
    val recv: Long,
    val et: Long,
    val dt: Long,
    val action: Int,
    val aidx: Int,
    val pc: Int,
    val hist: Int,
    val flags: Int,
    val source: Int,
    val dev: Int,
    val btn: Int,
    val cls: Int,
) {
    val samples = ArrayList<PSample>()

    /** 사건의 현재 표본(hi == hist), 포인터 순서. */
    fun current(): List<PSample> = samples.filter { it.hi == hist }
}

data class PMark(val t: Long, val evseq: Long, val code: Int, val a: Int, val b: Int)

class ParsedRec(
    val header: List<Long>,
    val events: List<PEvent>,
    val marks: List<PMark>,
)

object RecParse {
    private val lineRe = Regex("^[A-Z](,-?[0-9]{1,12}){0,40}$")

    /** 기록 글 → [ParsedRec]. strict 이면 틀린 줄에서 IllegalArgumentException, 아니면 그 줄을 건너뛴다. */
    fun parse(text: String, strict: Boolean = true): ParsedRec {
        var header: List<Long> = emptyList()
        val events = ArrayList<PEvent>()
        val marks = ArrayList<PMark>()
        var lineNo = 0
        for (raw in text.lineSequence()) {
            lineNo++
            val line = raw.trim()
            if (line.isEmpty()) continue
            try {
                require(lineRe.matches(line)) { "줄 모양이 틀림" }
                val parts = line.split(',')
                val v = parts.drop(1).map { it.toLong() }
                when (parts[0]) {
                    "H" -> header = v
                    "E" -> {
                        require(v.size == RecFormat.E_COLS) { "E 칸 수 ${v.size}" }
                        events += PEvent(
                            v[0], v[1].toInt(), v[2], v[3], v[4], v[5].toInt(), v[6].toInt(), v[7].toInt(),
                            v[8].toInt(), v[9].toInt(), v[10].toInt(), v[11].toInt(), v[12].toInt(), v[13].toInt(),
                        )
                    }
                    "P" -> {
                        require(v.size == RecFormat.P_COLS) { "P 칸 수 ${v.size}" }
                        val e = events.lastOrNull()
                        require(e != null && e.seq == v[0]) { "앞 E 줄과 차례가 안 맞는 P" }
                        e.samples += PSample(
                            v[1].toInt(), v[2], v[3].toInt(), v[4].toInt(),
                            Float.fromBits(v[5].toInt()), Float.fromBits(v[6].toInt()), Float.fromBits(v[7].toInt()),
                            v[14].toInt(), v[15].toInt(), v[16].toInt(), v[17].toInt(),
                        )
                    }
                    "M" -> {
                        require(v.size == RecFormat.M_COLS) { "M 칸 수 ${v.size}" }
                        marks += PMark(v[0], v[1], v[2].toInt(), v[3].toInt(), v[4].toInt())
                    }
                    else -> throw IllegalArgumentException("모르는 종류 ${parts[0]}")
                }
            } catch (e: IllegalArgumentException) {
                if (strict) throw IllegalArgumentException("$lineNo 째 줄: ${e.message}")
            }
        }
        return ParsedRec(header, events, marks)
    }
}

// ── 모의 장치 ────────────────────────────────────────────────────────────────

/** 모의에서 쓰는 도구. 앱의 InkTool 은 안드로이드 파일에 있어 이름과 draws 만 옮겼다. */
data class SimTool(val name: String, val draws: Boolean) {
    companion object {
        val PEN = SimTool("pen", true)
        val MARKER = SimTool("marker", true)
        val TEXT = SimTool("text", false)
        val ERASER = SimTool("eraser", false)
    }
}

/**
 * 녹화한 펜 흐름을 InkOverlay 와 같은 순서로 PenGate · PenJoin · Stitcher 에 먹이고 M 줄을 다시 만든다.
 *
 * 입력으로 쓰는 것(녹화에 없는 앱 안쪽 값이라 기록된 M 줄에서 가져온다): 길잡이(ROUTE 줄 = 웹 · 버림 · 잉크),
 * 닫힘(OPEN_CLEARED 줄). 그 밖에 canInk 는 "그 포인터가 펜(STYLUS · ERASER)인가" 로 줄였다(영역 안쪽 검사는 녹화에 없다).
 * 비교에서 빼는 줄: ROUTE · STEP(입력) · ACK(웹이 늦게 보내는 답이라 다시 만들 수 없다).
 *
 * 이어 붙이기(Stitch.ENABLED)는 꺼진 모습만 옮겼다 — 켜져 있으면 시간이 흐른 뒤 도는 dueRunnable 이 필요한데 녹화로는 알 수 없다.
 */
class ReplaySim(
    private val gateConfig: PenGateConfig = WEB_GATE,
    private val tool: SimTool = SimTool.PEN,
    private val sdk33: Boolean = true,
) {
    companion object {
        /** 웹의 GATE(foms-production-pen-native.js): {on 0.09, off 0.09, confirm 0.2, revive_px 10, stitch_ms 0, stitch_px 0}. */
        val WEB_GATE: PenGateConfig = PenGateConfig.fromWeb(0.09, 0.09, 0.2, 10.0, 0.0, 0.0)

        /** 녹화의 시각은 0 근처에서 시작한다. 앱의 `lastPenUpMs > 0` 검사를 그대로 두려고 모든 시각에 더한다. */
        const val BASE_MS = 1_000_000L

        const val ROUTE_WEB = 0
        const val ROUTE_DROP = 1
        const val ROUTE_INK = 2
        private const val FLAG_CANCELED = 0x20

        // MotionEvent 동작 값(안드로이드 클래스를 못 쓰니 숫자로)
        const val A_DOWN = 0
        const val A_UP = 1
        const val A_MOVE = 2
        const val A_CANCEL = 3
        const val A_POINTER_DOWN = 5
        const val A_POINTER_UP = 6
        private const val TOOL_STYLUS = 2
        private const val TOOL_ERASER = 4
    }

    private var gate = PenGate(gateConfig)
    private val stitcher = Stitcher()
    private val join = PenJoin()
    private val smoother = Smoother()

    private var route = ROUTE_WEB
    private var penPointer = -1
    private var lastPenUpMs = Long.MIN_VALUE / 2

    private var segTool: SimTool? = null
    private var segAlive = false
    private var segStitched = false
    private var segN = 0
    private var segPmax = 0f
    private var segFirstMs = 0L
    private var segLastMs = 0L
    private var segGapMs = -1L
    private var segUpMs = -1L
    private var segJump = -1f
    private var segEnd: PenSample? = null
    private var segPtsCount = 0
    private var heldCount = 0
    private var nextId = 1L

    private var curSeq = 0L
    private var curT = 0L

    /** 모의가 만든 M 줄(차례대로). */
    val marks = ArrayList<PMark>()

    /** 한 사건을 돌리다 난 오류(앱이라면 죽었을 자리). */
    val errors = ArrayList<String>()

    private fun mark(code: Int, a: Int, b: Int) {
        marks += PMark(curT, curSeq, code, a, b)
    }

    /** 기록 전체를 돌려 모의 M 줄을 돌려준다. */
    fun replay(rec: ParsedRec): List<PMark> {
        val routes = HashMap<Long, Int>()
        val clears = HashSet<Long>()
        for (m in rec.marks) {
            if (m.code == RecFormat.MK_ROUTE) routes[m.evseq] = m.a
            if (m.code == RecFormat.MK_OPEN_CLEARED) clears += m.evseq
        }
        for (ev in rec.events) {
            curSeq = ev.seq
            curT = ev.et
            try {
                if (ev.layer == RecFormat.LAYER_TOUCH) dispatch(ev, routes[ev.seq])
                if (ev.seq in clears) onClosed()
            } catch (e: RuntimeException) {
                errors += "evseq=${ev.seq}: ${e.javaClass.simpleName} ${e.message}"
            }
        }
        return marks
    }

    // ── InkOverlay.dispatchTouchEvent ──

    private fun isPenTool(t: Int) = t == TOOL_STYLUS || t == TOOL_ERASER

    /** [routeMark] = 이 사건에 기록된 ROUTE 줄의 a(0 웹 · 1 버림 · 2 잉크), 없으면 null. */
    private fun dispatch(ev: PEvent, routeMark: Int?) {
        when (ev.action) {
            A_DOWN -> {
                penPointer = -1
                route = routeMark ?: ROUTE_WEB
            }
            A_POINTER_DOWN -> if (route != ROUTE_INK && routeMark == ROUTE_INK) route = ROUTE_INK
        }
        if (route == ROUTE_INK) handleInk(ev)
        if (ev.action == A_UP || ev.action == A_CANCEL) route = ROUTE_WEB
    }

    private fun sampleOf(t: Long, s: PSample): PenSample =
        PenSample(t + BASE_MS, s.x, s.y, s.p, if (s.tool == TOOL_ERASER) PenTool.ERASER else PenTool.STYLUS)

    private fun handleInk(ev: PEvent) {
        val cur = ev.current()
        when (ev.action) {
            A_DOWN, A_POINTER_DOWN -> {
                val s = cur.getOrNull(ev.aidx) ?: return
                if (penPointer < 0 && isPenTool(s.tool)) startSegment(ev, s)
            }
            A_MOVE -> {
                val i = if (penPointer >= 0) cur.indexOfFirst { it.pid == penPointer } else -1
                if (i < 0) {
                    if (penPointer >= 0) mark(RecFormat.MK_PEN_LOST, penPointer, ev.pc)
                    return
                }
                for (h in 0 until ev.hist) {
                    val hs = ev.samples.firstOrNull { it.hi == h && it.pid == penPointer } ?: continue
                    takeSample(sampleOf(hs.t, hs))
                }
                takeSample(sampleOf(ev.et, cur[i]))
            }
            A_UP, A_POINTER_UP -> {
                val s = cur.getOrNull(ev.aidx) ?: return
                if (penPointer < 0 || s.pid != penPointer) return
                if (sdk33 && (ev.flags and FLAG_CANCELED) != 0) {
                    cancelSegment(ev.et + BASE_MS)
                } else {
                    takeSample(sampleOf(ev.et, s))
                    finishSegment(ev.et + BASE_MS)
                }
            }
            A_CANCEL -> if (penPointer >= 0) cancelSegment(ev.et + BASE_MS)
        }
    }

    // ── InkOverlay.startSegment ~ cancelSegment ──

    private fun startSegment(ev: PEvent, s: PSample) {
        penPointer = s.pid
        if (gate.config != gateConfig) gate = PenGate(gateConfig)
        val t = tool
        val down = ev.et + BASE_MS
        openSegment(down, s.x, s.y, afterUp = true)
        if (t.draws && join.canJoin(down, s.x, s.y, t, gate.config.stitchMs, gate.config.stitchPx)) {
            segStitched = true
            gate.continueLine()
            mark(RecFormat.MK_JOIN, (segJump * 10f).toInt(), segUpMs.toInt())
        }
        if (t.draws) {
            if (stitcher.onDown(down, s.x, s.y)) sendHeld()
        } else if (stitcher.flush()) {
            sendHeld()
        }
        takeSample(sampleOf(ev.et, s))
    }

    private fun openSegment(startMs: Long, x: Float, y: Float, afterUp: Boolean) {
        segTool = tool
        segAlive = false
        segEnd = null
        segPtsCount = 0
        smoother.reset()
        segN = 0
        segPmax = 0f
        segFirstMs = startMs
        segLastMs = startMs
        segGapMs = if (lastPenUpMs > 0) startMs - lastPenUpMs else -1L
        segUpMs = if (afterUp) join.upGapMs(startMs) else -1L
        segJump = join.jumpPx(x, y)
        segStitched = false
        mark(RecFormat.MK_SEG_START, if (afterUp) 1 else 0, if (segGapMs < 0) -1 else minOf(segGapMs, 600000L).toInt())
    }

    private fun takeSample(s: PenSample) {
        var t = segTool ?: return
        val out = gate.accept(s)
        if (gate.lastCut != null && cutSegment(t, s)) t = segTool ?: return
        segN++
        if (s.pressure > segPmax) segPmax = s.pressure
        segLastMs = s.tMs
        if (out.isEmpty()) return
        if (!segAlive) {
            segAlive = true
            mark(RecFormat.MK_ALIVE, segN, (s.pressure * 1000f).toInt())
            val anchor = if (segStitched) join.end else null
            if (anchor != null) {
                val f = out.first()
                drawPoint(smoother.add(PenSample(f.tMs, anchor.first, anchor.second, f.pressure, f.tool)))
            } else if (t.draws) {
                stitcher.onAlive()
            }
        }
        for (p in out) {
            if (t.draws) drawPoint(smoother.add(p)) else segEnd = p
        }
    }

    private fun drawPoint(p: PenSample) {
        segEnd = p
        segPtsCount++
    }

    private fun cutSegment(t: SimTool, s: PenSample): Boolean {
        if (t.name == "text") return false
        mark(RecFormat.MK_CUT, segN, (s.pressure * 1000f).toInt())
        if (t.draws) {
            saveDrawn(t, segLastMs, cut = true)
            stitcher.flush()
            sendHeld()
        } else {
            mark(RecFormat.MK_SAVE, segN, 5)
        }
        lastPenUpMs = segLastMs
        if (!t.draws) join.notSaved()
        openSegment(s.tMs, s.x, s.y, afterUp = false)
        if (t.draws) stitcher.onDown(s.tMs, s.x, s.y)
        return true
    }

    private fun saveDrawn(t: SimTool, endMs: Long, cut: Boolean = false): Boolean {
        smoother.drain().forEach(::drawPoint)
        val end = checkNotNull(segEnd) { "saveDrawn 인데 그린 점이 없다" }
        join.saved(end.x, end.y, t)
        val joined = stitcher.onSaved(end.x, end.y, endMs)
        mark(RecFormat.MK_SAVE, segN, (if (cut) 1 else 0) or (if (joined) 2 else 0))
        if (!joined && heldCount > 0) sendHeldData()
        heldCount += segPtsCount
        return joined
    }

    private fun finishSegment(upMs: Long) {
        val t = segTool
        val verdict = gate.finish()
        lastPenUpMs = upMs
        join.up(upMs)
        penPointer = -1
        segTool = null
        if (t == null) return
        if (!t.draws || verdict !is PenStrokeVerdict.Save) join.notSaved()
        if (verdict is PenStrokeVerdict.Save) {
            if (t.draws) {
                saveDrawn(t, upMs)
                if (!Stitch.ENABLED) {
                    stitcher.flush()
                    sendHeld()
                }
            } else {
                mark(RecFormat.MK_SAVE, segN, 4)
            }
        } else {
            mark(RecFormat.MK_DROP, segN, (segPmax * 1000f).toInt())
            if (t.draws) stitcher.onDropped()
        }
    }

    private fun cancelSegment(nowMs: Long) {
        val t = segTool
        gate.cancel()
        penPointer = -1
        segTool = null
        lastPenUpMs = nowMs
        join.up(nowMs)
        join.notSaved()
        if (t == null) return
        mark(RecFormat.MK_CANCEL, segN, minOf(maxOf(nowMs - segFirstMs, 0L), Int.MAX_VALUE.toLong()).toInt())
        if (t.draws) stitcher.onDropped()
    }

    private fun sendHeld() = sendHeldData()

    private fun sendHeldData() {
        if (heldCount == 0) return
        val id = nextId++
        mark(RecFormat.MK_SEND, id.toInt(), heldCount)
        heldCount = 0
    }

    private fun onClosed() {
        if (segTool != null) {
            mark(RecFormat.MK_OPEN_CLEARED, segN, penPointer)
            gate.cancel()
            segTool = null
        }
        penPointer = -1
        stitcher.flush()
        join.clear()
        heldCount = 0
    }
}

// ── 맞춰 보기 ────────────────────────────────────────────────────────────────

/** 비교하는 M 줄 종류: 앱이 스스로 내리는 판단. ROUTE · STEP 은 입력, ACK 는 늦게 오는 답이라 뺀다. */
val REPLAYABLE_CODES: Set<Int> = setOf(
    RecFormat.MK_SEG_START, RecFormat.MK_JOIN, RecFormat.MK_ALIVE, RecFormat.MK_CUT, RecFormat.MK_SAVE,
    RecFormat.MK_DROP, RecFormat.MK_CANCEL, RecFormat.MK_SEND, RecFormat.MK_PEN_LOST, RecFormat.MK_OPEN_CLEARED,
)

private val CODE_NAMES = mapOf(
    RecFormat.MK_ROUTE to "ROUTE", RecFormat.MK_SEG_START to "SEG_START", RecFormat.MK_JOIN to "JOIN",
    RecFormat.MK_ALIVE to "ALIVE", RecFormat.MK_CUT to "CUT", RecFormat.MK_SAVE to "SAVE", RecFormat.MK_DROP to "DROP",
    RecFormat.MK_CANCEL to "CANCEL", RecFormat.MK_SEND to "SEND", RecFormat.MK_ACK to "ACK",
    RecFormat.MK_PEN_LOST to "PEN_LOST", RecFormat.MK_OPEN_CLEARED to "OPEN_CLEARED", RecFormat.MK_STEP to "STEP",
)

fun markName(code: Int): String = CODE_NAMES[code] ?: "M$code"

fun describe(m: PMark): String = "${markName(m.code)}(${m.a},${m.b})"

class CodeStat(val code: Int) {
    var recorded = 0
    var sim = 0
    var exact = 0

    /** 같은 사건에서 종류는 맞는데 값(a · b)이 다른 쌍. */
    var valueDiff = 0
}

class CompareReport(
    val recorded: Int,
    val sim: Int,
    val exact: Int,
    val valueDiff: Int,
    val perCode: Map<Int, CodeStat>,
    val mismatches: List<String>,
) {
    /** 맞은 줄 / 더 많은 쪽 줄 수. 기록에만 있거나 모의에만 있는 줄도 모두 깎는다. 둘 다 0 이면 100. */
    val agreementPct: Double
        get() = if (maxOf(recorded, sim) == 0) 100.0 else exact * 100.0 / maxOf(recorded, sim)

    fun lines(maxMismatch: Int = 20): List<String> {
        val out = ArrayList<String>()
        out += "일치 %.1f%% (맞음 %d / 기록 %d · 모의 %d · 값만 다름 %d)".format(Locale.ROOT, agreementPct, exact, recorded, sim, valueDiff)
        for (s in perCode.values.sortedBy { it.code }) {
            out += "  %-13s 기록 %d · 모의 %d · 맞음 %d · 값만 다름 %d".format(Locale.ROOT, markName(s.code), s.recorded, s.sim, s.exact, s.valueDiff)
        }
        mismatches.take(maxMismatch).forEach { out += "  ! $it" }
        if (mismatches.size > maxMismatch) out += "  ... 어긋난 곳 ${mismatches.size - maxMismatch}개 더"
        return out
    }
}

object ReplayCompare {
    /**
     * 사건(evseq)마다 기록한 판단 줄과 모의 줄을 차례대로 맞춘다(가장 긴 공통 부분열).
     * 남은 줄 가운데 같은 종류끼리는 "값만 다름", 그래도 남으면 한쪽에만 있는 줄이다.
     */
    fun compare(recorded: List<PMark>, sim: List<PMark>): CompareReport {
        val rec = recorded.filter { it.code in REPLAYABLE_CODES }.groupBy { it.evseq }
        val mod = sim.filter { it.code in REPLAYABLE_CODES }.groupBy { it.evseq }
        val stats = sortedMapOf<Int, CodeStat>()
        fun stat(c: Int) = stats.getOrPut(c) { CodeStat(c) }
        var exact = 0
        var valueDiff = 0
        val mismatches = ArrayList<String>()
        for (seq in (rec.keys + mod.keys).toSortedSet()) {
            val r = rec[seq].orEmpty()
            val m = mod[seq].orEmpty()
            r.forEach { stat(it.code).recorded++ }
            m.forEach { stat(it.code).sim++ }
            val (matchR, matchM) = lcs(r, m)
            for (i in matchR) stat(r[i].code).exact++
            exact += matchR.size
            val restR = r.indices.filter { it !in matchR }.toMutableList()
            val restM = m.indices.filter { it !in matchM }.toMutableList()
            val usedM = HashSet<Int>()
            for (ri in restR.toList()) {
                val mi = restM.firstOrNull { it !in usedM && m[it].code == r[ri].code } ?: continue
                usedM += mi
                restR.remove(ri)
                restM.remove(mi)
                valueDiff++
                stat(r[ri].code).valueDiff++
                mismatches += "evseq=$seq 값 다름: 기록 ${describe(r[ri])} / 모의 ${describe(m[mi])}"
            }
            for (ri in restR) mismatches += "evseq=$seq 기록에만: ${describe(r[ri])}"
            for (mi in restM) mismatches += "evseq=$seq 모의에만: ${describe(m[mi])}"
        }
        return CompareReport(
            recorded = rec.values.sumOf { it.size },
            sim = mod.values.sumOf { it.size },
            exact = exact,
            valueDiff = valueDiff,
            perCode = stats,
            mismatches = mismatches,
        )
    }

    /** 두 목록의 가장 긴 공통 부분열에서 맞은 자리(앞 목록 · 뒤 목록)를 돌려준다. 같음 = 종류 · a · b 모두. */
    private fun lcs(r: List<PMark>, m: List<PMark>): Pair<Set<Int>, Set<Int>> {
        fun same(x: PMark, y: PMark) = x.code == y.code && x.a == y.a && x.b == y.b
        val dp = Array(r.size + 1) { IntArray(m.size + 1) }
        for (i in r.indices.reversed()) for (j in m.indices.reversed()) {
            dp[i][j] = if (same(r[i], m[j])) dp[i + 1][j + 1] + 1 else maxOf(dp[i + 1][j], dp[i][j + 1])
        }
        val ri = HashSet<Int>()
        val mi = HashSet<Int>()
        var i = 0
        var j = 0
        while (i < r.size && j < m.size) {
            if (same(r[i], m[j])) {
                ri += i; mi += j; i++; j++
            } else if (dp[i + 1][j] >= dp[i][j + 1]) i++ else j++
        }
        return ri to mi
    }
}

// ── 문턱만 돌리기 ────────────────────────────────────────────────────────────

/** 펜 획 하나(DOWN ~ UP)를 새 PenGate 에 넣어 본 결과. */
class GateStroke(
    val startMs: Long,
    val samples: Int,
    val maxPressure: Float,
    val cuts: Int,
    val drawn: Int,
    val saved: Boolean,
)

/**
 * 녹화의 펜 획을 PenGate 에만 먹여 규칙 후보를 빠르게 겨룬다(앱 안쪽 흐름 없이).
 * 획 = 레이어 0 에서 펜 포인터가 DOWN 으로 시작해 UP · CANCEL 로 끝날 때까지. 길잡이 · 영역은 따지지 않는다.
 */
object GateReplay {
    fun strokes(rec: ParsedRec, config: PenGateConfig = ReplaySim.WEB_GATE): List<GateStroke> {
        val out = ArrayList<GateStroke>()
        var gate: PenGate? = null
        var pid = -1
        var start = 0L
        var n = 0
        var pmax = 0f
        var cuts = 0
        var drawn = 0

        fun feed(s: PenSample) {
            val g = gate ?: return
            val pts = g.accept(s)
            if (g.lastCut != null) cuts++
            n++
            if (s.pressure > pmax) pmax = s.pressure
            drawn += pts.size
        }

        fun sample(t: Long, s: PSample) = PenSample(
            t, s.x, s.y, s.p, if (s.tool == 4) PenTool.ERASER else PenTool.STYLUS,
        )

        fun close(save: Boolean) {
            out += GateStroke(start, n, pmax, cuts, drawn, save)
            gate = null
            pid = -1
        }

        for (ev in rec.events) {
            if (ev.layer != RecFormat.LAYER_TOUCH) continue
            val cur = ev.current()
            when (ev.action) {
                ReplaySim.A_DOWN, ReplaySim.A_POINTER_DOWN -> {
                    val s = cur.getOrNull(ev.aidx) ?: continue
                    if (pid < 0 && (s.tool == 2 || s.tool == 4)) {
                        gate = PenGate(config)
                        pid = s.pid
                        start = ev.et
                        n = 0; pmax = 0f; cuts = 0; drawn = 0
                        feed(sample(ev.et, s))
                    }
                }
                ReplaySim.A_MOVE -> if (pid >= 0) {
                    val i = cur.indexOfFirst { it.pid == pid }
                    if (i >= 0) {
                        for (h in 0 until ev.hist) {
                            ev.samples.firstOrNull { it.hi == h && it.pid == pid }?.let { feed(sample(it.t, it)) }
                        }
                        feed(sample(ev.et, cur[i]))
                    }
                }
                ReplaySim.A_UP, ReplaySim.A_POINTER_UP -> if (pid >= 0) {
                    val s = cur.getOrNull(ev.aidx)
                    if (s != null && s.pid == pid) {
                        feed(sample(ev.et, s))
                        val v = gate!!.finish()
                        close(v is PenStrokeVerdict.Save)
                    }
                }
                ReplaySim.A_CANCEL -> if (pid >= 0) {
                    gate!!.cancel()
                    close(false)
                }
            }
        }
        return out
    }
}
