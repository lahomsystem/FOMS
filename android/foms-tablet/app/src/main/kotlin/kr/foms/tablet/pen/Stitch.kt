package kr.foms.tablet.pen

import kotlin.math.hypot

/**
 * 획 잇기 — 손날을 대고 쓰면 펜이 잠깐 떴다가(UP) 곧바로 같은 자리에 다시 닿는다(DOWN).
 * 이렇게 끊긴 두 조각을 한 획으로 잇는다. 이 파일은 안드로이드를 모른다(시험에서 그대로 돌린다).
 *
 * 규칙: 앞 조각이 UP 된 뒤 [Stitch.STITCH_MS] 동안 보내지 않고 기다린다. 그 안에 새 펜 DOWN 이
 * 앞 조각 끝(마지막으로 그린 점)에서 [Stitch.STITCH_PX](화면 px) 안에 오고, 그 조각이 PenGate 로
 * 살아나면 같은 획으로 잇는다. 기다림이 끝나면 획을 보낸다.
 */
object Stitch {
    /**
     * 꺼 둠(12-14 사장님 "끄고 운영에 올리기"). 운영 태블릿에서 작게 쓴 32획 가운데 12획이
     * 앞 획에 붙어(간격 0.09~0.18초) 쓰지 않은 곧은 선이 생겼다. 설계 · 그림 펜 앱들도 따로 그은 획을
     * 붙이지 않는다. 끄면 획은 펜을 떼는 즉시 보낸다(기다림 없음).
     */
    const val ENABLED = false
    const val STITCH_MS = 180L
    const val STITCH_PX = 24f

    /** 앞 조각(UP 시각 · 끝 점) 뒤에 온 새 DOWN 을 이을 수 있는가. */
    fun canJoin(
        prevUpMs: Long,
        prevEndX: Float,
        prevEndY: Float,
        downMs: Long,
        downX: Float,
        downY: Float,
        maxMs: Long = STITCH_MS,
        maxPx: Float = STITCH_PX,
    ): Boolean {
        val gap = downMs - prevUpMs
        return gap in 0..maxMs && hypot(downX - prevEndX, downY - prevEndY) <= maxPx
    }
}

/**
 * 잇기 판단만 하는 상태 기계. 점 · 젖은 선 같은 실제 자료는 부르는 쪽이 들고 있고,
 * 이 클래스는 "지금 보낼까 · 이을까" 만 알려 준다. 시간은 부르는 쪽이 넘긴다(시험에서 그대로 돌린다).
 *
 * 부르는 차례: 조각마다 [onDown] → (살아나면) [onAlive] → [onSaved] 또는 [onDropped].
 * 그 사이사이 시간이 흐르면 [due] 를 불러 기다림이 끝났는지 본다.
 */
class Stitcher(
    private val maxMs: Long = Stitch.STITCH_MS,
    private val maxPx: Float = Stitch.STITCH_PX,
) {
    private var held = false
    private var heldUpMs = 0L
    private var heldEndX = 0f
    private var heldEndY = 0f

    /** 지금 열린 조각이 앞 획에 이을 후보인가(DOWN 이 시간 · 거리 안). */
    private var candidate = false

    /** 지금 열린 조각이 살아나서 앞 획에 이어졌는가. */
    private var joined = false

    /** 보내기를 기다리는 획이 있는가. */
    val hasHeld: Boolean get() = held

    /** 앞 획 끝 점(이어 그릴 때 젖은 선을 여기서 시작한다). */
    val heldEndXY: Pair<Float, Float> get() = heldEndX to heldEndY

    /**
     * 새 조각의 DOWN. true 면 기다리던 앞 획을 지금 보내야 한다(이을 수 없는 자리 · 시간).
     */
    fun onDown(downMs: Long, x: Float, y: Float): Boolean {
        candidate = false
        joined = false
        if (!held) return false
        if (Stitch.canJoin(heldUpMs, heldEndX, heldEndY, downMs, x, y, maxMs, maxPx)) {
            candidate = true
            return false
        }
        held = false
        return true
    }

    /** 열린 조각이 처음 살아났을 때. true 면 앞 획에 잇는다. */
    fun onAlive(): Boolean {
        joined = candidate && held
        candidate = false
        return joined
    }

    /**
     * 열린 조각이 저장으로 끝났을 때. 이어졌으면 앞 획의 끝이 늘어나고, 아니면 이 조각이 새로 기다린다.
     * 돌려주는 값: 이 조각이 앞 획에 이어졌는가.
     */
    fun onSaved(endX: Float, endY: Float, upMs: Long): Boolean {
        val wasJoined = joined
        held = true
        heldUpMs = upMs
        heldEndX = endX
        heldEndY = endY
        candidate = false
        joined = false
        return wasJoined
    }

    /** 열린 조각이 버려졌을 때(헛선 · 취소). 앞 획은 그대로 기다린다. */
    fun onDropped() {
        candidate = false
        joined = false
    }

    /**
     * 기다림이 끝났는가. true 면 앞 획을 지금 보내야 한다(상태는 비워진다).
     * 이을 후보 조각이 열려 있거나 이미 이어진 조각이 열려 있으면 끝날 때까지 기다린다.
     */
    fun due(nowMs: Long, segmentOpen: Boolean): Boolean {
        if (!held) return false
        if (segmentOpen && (candidate || joined)) return false
        if (nowMs - heldUpMs < maxMs) return false
        held = false
        return true
    }

    /** 기다리던 앞 획을 바로 보낸다(도구 바꿈 · 잠금 등). true 면 보낼 것이 있었다. */
    fun flush(): Boolean {
        val had = held
        held = false
        candidate = false
        joined = false
        return had
    }
}
