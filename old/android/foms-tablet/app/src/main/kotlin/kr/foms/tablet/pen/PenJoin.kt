package kr.foms.tablet.pen

import kotlin.math.hypot

/**
 * 이어 붙이기(0.4.0) — 앞 획과 새로 닿은 펜 사이를 재고, 새 조각을 앞 선에 이을지 정한다.
 * 이 파일은 안드로이드를 모른다(시험에서 그대로 돌린다).
 *
 * 까닭(12-19): 올도큐브 iPlay 60 Pad Pro(t1201)에 손바닥을 반쯤 대고 'ㅇ' 을 10번 쓰니 41획이 됐다.
 * 손바닥은 앱 창에 닿지도 않는데 펜을 누르고 있는 채로 기기가 획 중간에 UP 을 보냈다(조각 80~390ms,
 * 끝 필압 0.2~0.3). 다시 닿은 조각 가운데는 최대 필압이 0.075~0.195 뿐인 것이 있어 확정 문턱(0.2)을 못 넘고
 * 버려졌다. 확정 문턱은 뜬 펜 가짜 선(최대 0.094~0.113) 때문에 낮출 수 없어서, 앞 선에 바로 이어지는
 * 조각만 확정을 건너뛴다([PenGate.continueLine]).
 *
 * 규칙: 바로 앞 획이 저장됐고, 같은 도구(색 · 굵기까지)이며, 그 펜 UP 뒤 stitchMs 안에 내린 DOWN 이
 * 앞 획의 마지막으로 그린 점에서 stitchPx(화면 px) 안이면 잇는다. 둘 중 하나라도 0 이면 잇지 않는다.
 *
 * 요약에 적는 upms(앞 펜 UP 뒤 ms) · jump(앞 획 마지막 그린 점에서 이 조각 첫 표본까지 px)도 여기서 잰다.
 * 펜을 대고 있는 채 끊긴 조각(PenGate 규칙 3)은 펜 UP 이 없었으니 upms 를 재지 않는다 — 부르는 쪽 몫.
 */
class PenJoin {
    private var hasUp = false
    private var upMs = 0L
    private var hasEnd = false
    private var endX = 0f
    private var endY = 0f
    private var lastSaved = false
    private var lastTool: Any? = null

    /** 앞 획의 마지막으로 그린 점(화면 px). 아직 그린 획이 없으면 null. */
    val end: Pair<Float, Float>? get() = if (hasEnd) endX to endY else null

    /** 선을 그리는 조각을 저장했다(펜을 떼서든, 다시 눌러 끊어서든). [x] · [y] 는 마지막으로 그린 점. */
    fun saved(x: Float, y: Float, tool: Any) {
        hasEnd = true
        endX = x
        endY = y
        lastSaved = true
        lastTool = tool
    }

    /** 조각이 저장되지 않았거나 선을 그리지 않는 도구였다. 그린 점은 jump 를 재려고 남겨 둔다. */
    fun notSaved() {
        lastSaved = false
    }

    /** 펜을 실제로 뗐다(UP 또는 취소). */
    fun up(ms: Long) {
        hasUp = true
        upMs = ms
    }

    /** 앞 펜 UP 뒤 몇 ms 만에 내렸나. 앞 UP 이 없으면 -1. */
    fun upGapMs(downMs: Long): Long = if (hasUp) downMs - upMs else -1L

    /** 앞 획 마지막 그린 점에서 ([x], [y]) 까지 px. 그린 점이 없으면 -1. */
    fun jumpPx(x: Float, y: Float): Float = if (hasEnd) hypot(x - endX, y - endY) else -1f

    /** 지금 내린 펜 DOWN 을 앞 선에 이을까. */
    fun canJoin(downMs: Long, x: Float, y: Float, tool: Any, maxMs: Long, maxPx: Float): Boolean {
        if (maxMs <= 0L || maxPx <= 0f) return false
        if (!hasUp || !hasEnd || !lastSaved || tool != lastTool) return false
        return Stitch.canJoin(upMs, endX, endY, downMs, x, y, maxMs, maxPx)
    }

    /** 쓰기 화면이 닫혔다 — 다음 화면의 첫 획은 앞 획이 없는 것으로 본다. */
    fun clear() {
        hasUp = false
        hasEnd = false
        lastSaved = false
        lastTool = null
    }
}
