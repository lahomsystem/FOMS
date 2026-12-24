package kr.foms.tablet.diag

import kr.foms.tablet.pen.PenGate
import kr.foms.tablet.pen.PenGateStats
import kr.foms.tablet.pen.PenSample
import kr.foms.tablet.pen.PenStrokeVerdict
import kr.foms.tablet.pen.PenTool
import java.util.Locale
import kotlin.math.hypot
import kotlin.math.roundToInt

/**
 * 획 요약(서버 pen_log.py 형식)을 만드는 곳. 값은 평범한 Map 이고 [DiagJson] 으로 글자가 된다.
 * 형식은 BRIDGE.md "diag 한 획 요약" 에 적었다.
 */
object DiagSummary {
    /** 진단 화면 시험 차례 이름 → 서버로 보내는 짧은 이름. MainActivity 단추도 이 순서를 쓴다. */
    val PHASE_CODES: Map<String, String> = linkedMapOf(
        "뜬 채 10초" to "hover",
        "보통 획 20" to "normal",
        "빨리 떼기 20" to "quick",
        "손날 대고 쓰기" to "palm",
        "펜 단추" to "button",
    )

    const val MAX_LIST = DiagRules.MAX_LIST

    fun phaseCode(name: String): String = PHASE_CODES[name] ?: "none"

    /** 기기 이름: 소문자로, `[a-z0-9_.-]` 만 남기고 24자로 자른다. 남는 것이 없으면 unknown. */
    fun devTag(model: String?): String =
        (model ?: "").lowercase(Locale.ROOT)
            .filter { it in 'a'..'z' || it in '0'..'9' || it == '_' || it == '.' || it == '-' }
            .take(24)
            .ifEmpty { "unknown" }

    /** 값을 고르게 솎아 [max] 개 이하로 만든다(처음과 끝은 남긴다). */
    fun thin(values: List<Double>, max: Int = MAX_LIST): List<Double> {
        // 0.3.9: 늘 새 목록을 돌려준다. 받은 목록을 그대로 돌려주면 줄에 넣은 요약이 다음 획에 덮여 쓰였다(12-18 운영 기록)
        if (values.size <= max) return ArrayList(values)
        return List(max) { i -> values[(i.toDouble() * (values.size - 1) / (max - 1)).roundToInt()] }
    }

    fun r1(v: Float): Double = (v * 10.0).roundToInt() / 10.0
    fun r3(v: Float): Double = (v * 1000.0).roundToInt() / 1000.0

    /** 앱 잉크(InkOverlay) 한 획 요약. */
    fun app(
        saved: Boolean,
        n: Int,
        ms: Long,
        pmax: Float,
        tail: Int,
        tailPx: Float,
        held: Int,
        joined: Boolean,
        lenPx: Float = 0f,
        boxPx: Float = 0f,
        gapMs: Long = -1L,
        model: String = "",
        canceled: Boolean = false,
        palm: Int = 0,
        cut: Boolean = false,
        upMs: Long = -1L,
        jumpPx: Float = -1f,
        stitched: Boolean = false,
    ): Map<String, Any> = linkedMapOf<String, Any>(
        "src" to "app",
        "gate" to if (saved) "save" else "drop",
        "n" to n,
        "ms" to ms,
        "pmax" to r3(pmax),
        "tail" to tail,
        "tailpx" to r1(tailPx),
        "held" to held,
        "stitch" to if (joined) 1 else 0,
        // 0.3.2: 움직인 길이 · 그은 범위(긴 변) px, 앞 펜 UP 뒤 몇 ms 에 내렸나(-1 = 첫 획), 기기 이름
        "len" to r1(lenPx),
        "box" to r1(boxPx),
        "gapms" to gapMs,
    ).also {
        if (model.isNotEmpty()) it["mdl"] = model
        // 0.3.5: 안드로이드가 획을 취소했나(손바닥 거부 등) · 획 동안 펜 아닌 손이 몇 번 닿았나
        if (canceled) it["cx"] = 1
        if (palm > 0) it["palm"] = palm
        // 0.3.8: 펜을 대고 있는 채 힘이 빠졌다 다시 눌러 끊은 앞 획(PenGate 규칙 3)
        if (cut) it["cut"] = 1
        // 0.4.0: 이어 붙이기 재기 — 앞 펜 UP 뒤 ms · 앞 획 마지막 그린 점에서 첫 표본까지 px · 이어 붙였나
        putJoinFields(it, upMs, jumpPx)
        if (stitched) it["stch"] = 1
    }

    /** upms · jump 를 넣는다. 잴 수 없으면(앞 UP · 앞 획이 없음, -1) 키를 넣지 않는다. */
    fun putJoinFields(m: MutableMap<String, Any>, upMs: Long, jumpPx: Float) {
        if (upMs >= 0L) m["upms"] = upMs
        if (jumpPx >= 0f && jumpPx.isFinite()) m["jump"] = r1(jumpPx)
    }
}

/**
 * 진단 화면(RawSignalView) 한 획을 모아 요약을 만든다. 안드로이드를 모른다(시험에서 그대로 돌린다).
 * 펜 DOWN 에 [begin], 펜 표본마다 [sample], 사건마다 [pointer](손가락 · touchMajor), UP 에 [end].
 * PenGate 를 같이 돌려서 이 획이 앱에서 저장될지(gate) 와 꼬리 · 보류 표본 수를 적는다.
 */
class DiagStroke(private val dev: String) {
    private val gate = PenGate()
    private var active = false
    private var phase = "none"
    private var tool = PenTool.STYLUS
    private val pressures = ArrayList<Double>()
    private val moves = ArrayList<Double>()
    private var n = 0
    private var firstMs = 0L
    private var lastMs = 0L
    private var lastX = 0f
    private var lastY = 0f
    private var pmax = 0f
    private var pmin = 0f
    private var finger = false
    private var tmaj = 0f
    private var before = PenGateStats()
    // 0.4.0: 앞 획과의 사이(앱 잉크의 upms · jump 와 같은 뜻). 앞 획의 끝은 PenGate 가 그리기로 한 마지막 점.
    private var prevUpMs = -1L
    private var prevEndX = 0f
    private var prevEndY = 0f
    private var hasPrevEnd = false
    private var upMs = -1L
    private var jump = -1f

    val isActive: Boolean get() = active

    fun begin(phaseName: String, eraser: Boolean) {
        if (active) gate.cancel()
        active = true
        phase = DiagSummary.phaseCode(phaseName)
        tool = if (eraser) PenTool.ERASER else PenTool.STYLUS
        pressures.clear()
        moves.clear()
        n = 0
        pmax = 0f
        pmin = 0f
        finger = false
        tmaj = 0f
        before = gate.stats()
        upMs = -1L
        jump = -1f
    }

    /** 이 획 동안 사건에 들어 있던 포인터 하나(펜 포함). */
    fun pointer(isFinger: Boolean, touchMajor: Float) {
        if (!active) return
        if (isFinger) finger = true
        if (touchMajor.isFinite() && touchMajor > tmaj) tmaj = touchMajor
    }

    fun sample(tMs: Long, x: Float, y: Float, pressure: Float) {
        if (!active) return
        if (n == 0) {
            if (prevUpMs >= 0L) upMs = tMs - prevUpMs
            if (hasPrevEnd) jump = hypot(x - prevEndX, y - prevEndY)
            firstMs = tMs
            pmax = pressure
            pmin = pressure
        } else {
            moves += DiagSummary.r1(hypot(x - lastX, y - lastY))
            if (pressure > pmax) pmax = pressure
            if (pressure < pmin) pmin = pressure
        }
        n++
        lastMs = tMs
        lastX = x
        lastY = y
        pressures += DiagSummary.r3(pressure)
        gate.accept(PenSample(tMs, x, y, pressure, tool))
    }

    /** 획을 닫고 요약을 돌려준다. 표본이 하나도 없으면 null. */
    fun end(canceled: Boolean, endAct: String = ""): Map<String, Any>? {
        if (!active) return null
        active = false
        val verdict = if (canceled) gate.cancel() else gate.finish()
        if (n == 0) return null
        prevUpMs = lastMs
        if (verdict is PenStrokeVerdict.Save && verdict.points.isNotEmpty()) {
            hasPrevEnd = true
            prevEndX = verdict.points.last().x
            prevEndY = verdict.points.last().y
        }
        val st = gate.stats()
        val out = linkedMapOf<String, Any>(
            "src" to "diag",
            "dev" to dev,
            "ph" to phase,
            "tool" to if (tool == PenTool.ERASER) "eraser" else "stylus",
            "n" to n,
            "ms" to lastMs - firstMs,
            "pmax" to DiagSummary.r3(pmax),
            "pmin" to DiagSummary.r3(pmin),
            "p" to DiagSummary.thin(pressures),
        )
        if (moves.isNotEmpty()) out["d"] = DiagSummary.thin(moves)
        out["gate"] = if (verdict is PenStrokeVerdict.Save) "save" else "drop"
        out["tail"] = st.droppedTailSamples - before.droppedTailSamples
        out["tailpx"] = DiagSummary.r1(st.droppedTailLengthPx - before.droppedTailLengthPx)
        out["held"] = st.revivedPendingSamples - before.revivedPendingSamples
        out["fing"] = if (finger) 1 else 0
        out["tmaj"] = DiagSummary.r1(tmaj)
        // 0.3.9: 획이 어떻게 끝났나(up 펜 뗌 · pup 다른 손이 남은 채 펜 뗌 · cancel 취소 · lost 펜이 사건에서 사라짐)와 창 전체 기록
        if (endAct.isNotEmpty()) out["end"] = endAct
        DiagSummary.putJoinFields(out, upMs, jump)
        out.putAll(WinTouch.fields())
        return out
    }
}
