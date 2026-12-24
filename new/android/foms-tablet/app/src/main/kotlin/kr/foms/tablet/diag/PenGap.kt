package kr.foms.tablet.diag

/**
 * 0.4.1: 펜 UP 부터 다음 펜 DOWN 사이에 펜이 떠 있다는 신호(HOVER)가 왔는지 센다.
 *
 * 12-19 올도큐브(t1201)에 손날을 다 대고 쓰면 약 0.1초 그리다 UP, 거의 늘 282ms 쉬고 다시 DOWN 이 되풀이됐다.
 * 같은 기록에서 진짜로 펜을 뗀 획 사이도 149~256ms · 30~60px 라 시간 · 거리로는 둘을 못 가른다.
 * 진짜로 떼면 펜이 화면 위에 떠 있다는 신호가 오고, 기기가 펜을 놓친 것이면 오지 않을 것이라 보고 잰다(짐작 — 재기 전엔 판정에 쓰지 않는다).
 *
 * 서버로 가는 키(앞 펜 UP 뒤 새로 댄 획에만):
 * - hv  : 사이에 온 HOVER 사건 수(ENTER · MOVE · EXIT 모두). 0 이어도 적는다
 * - hvx : 그중 HOVER_EXIT 수(펜이 감지 범위를 벗어남). 0 이면 키 없음
 * - hvf : 앞 UP 에서 첫 HOVER 까지 ms. 없으면 키 없음
 * - hvl : 마지막 HOVER 에서 이번 DOWN 까지 ms. 없으면 키 없음
 * 안드로이드를 모른다(사건 종류는 아래 상수로 받는다).
 */
object PenGap {
    const val ENTER = 0
    const val MOVE = 1
    const val EXIT = 2

    private var upMs = -1L
    private var count = 0
    private var exits = 0
    private var firstMs = -1L
    private var lastMs = -1L

    /** 펜 UP(또는 취소). 여기서부터 다음 DOWN 까지 센다. */
    @Synchronized
    fun up(tMs: Long) {
        upMs = tMs
        count = 0
        exits = 0
        firstMs = -1L
        lastMs = -1L
    }

    /** 펜 HOVER 사건 하나. 앞 UP 이 없으면 세지 않는다. */
    @Synchronized
    fun hover(tMs: Long, kind: Int) {
        if (upMs < 0) return
        count++
        if (kind == EXIT) exits++
        if (firstMs < 0) firstMs = tMs
        lastMs = tMs
    }

    /** 펜 DOWN 에서 부른다. 앞 UP 뒤 사이 기록을 돌려주고 다음 UP 까지 세기를 멈춘다. 앞 UP 이 없으면 빈 맵. */
    @Synchronized
    fun down(tMs: Long): Map<String, Any> {
        if (upMs < 0) return emptyMap()
        val out = linkedMapOf<String, Any>("hv" to count)
        if (exits > 0) out["hvx"] = exits
        if (firstMs >= 0) out["hvf"] = firstMs - upMs
        if (lastMs >= 0) out["hvl"] = tMs - lastMs
        upMs = -1L
        return out
    }
}
