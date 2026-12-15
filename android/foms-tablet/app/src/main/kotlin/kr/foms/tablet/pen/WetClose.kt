package kr.foms.tablet.pen

/**
 * 젖은 선을 닫는 끝 점(0.3.6).
 *
 * androidx.ink 는 앞 점과 자리 · 시간이 같은 점을 받지 않는다. 펜을 한자리에 잠깐 멈췄다 떼면
 * 끝 점이 앞 점과 같아 finishStroke 가 거절되고, 그동안 cancelStroke 로 젖은 선을 지워
 * 웹이 다시 그리기 전에 글자가 한 번 깜빡였다(12-15 사장님 "떼고 나서 모양이 바뀜").
 * 끝 점을 잉크가 못 받으면 앞 점에서 0.01px · 1ms 밀어 늘 받게 한다(눈에 안 보이는 거리).
 */
object WetClose {
    const val NUDGE_PX = 0.01f

    data class Pt(val x: Float, val y: Float, val tMs: Long)

    /** [last] 는 넣으려는 끝 점, [prev] 는 이미 넣은 점(없으면 null). */
    fun closing(last: Pt, prev: Pt?): Pt {
        if (prev == null) return last
        // 앞 점과 같은 규칙(InkOverlay.acceptable): 시간이 거꾸로가 아니고 자리가 다르면 그대로
        if (last.tMs >= prev.tMs && (last.x != prev.x || last.y != prev.y)) return last
        return Pt(prev.x + NUDGE_PX, prev.y, prev.tMs + 1)
    }
}
