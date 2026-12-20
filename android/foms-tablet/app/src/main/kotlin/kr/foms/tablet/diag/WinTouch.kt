package kr.foms.tablet.diag

/**
 * 0.3.9: 한 획 동안 창 전체에 닿은 모든 포인터를 적는다(손날이 어떤 종류로 오는지 가르려고).
 *
 * 화면 하나(View)는 자기 위에 닿은 포인터만 받는다. 손날이 다른 칸에 닿으면 안 보이므로
 * Activity.dispatchTouchEvent 에서 [note] 를 부른다. 획을 여는 쪽이 [begin], 닫는 쪽이 [fields].
 * 안드로이드를 모른다(도구 종류는 MotionEvent.TOOL_TYPE_* 정수 그대로 받는다).
 *
 * 서버로 가는 키:
 * - wpc  : 한 사건에 함께 있던 포인터 수의 최댓값(펜 포함)
 * - wtt  : 본 도구 종류 글자(u 모름 · f 손가락 · s 펜 · m 마우스 · e 지우개 · p 손바닥)
 * - wmaj : 펜 아닌 포인터의 touchMajor 최댓값(px)
 * - wat  : 펜 아닌 포인터를 처음 본 때 - 획 시작(ms). 획 전부터 닿아 있었으면 0. 없으면 키 없음
 * - wdn  : 획 동안 펜 아닌 포인터가 새로 내려온 수
 * - wcx  : 창이 받은 사건 중 취소(ACTION_CANCEL 또는 FLAG_CANCELED) 수
 */
object WinTouch {
    private var startMs = -1L
    private var maxPc = 0
    private var tools = 0
    private var maxMaj = 0f
    private var firstOtherMs = -1L
    private var downs = 0
    private var cancels = 0

    @Synchronized
    fun begin(tMs: Long) {
        startMs = tMs
        maxPc = 0
        tools = 0
        maxMaj = 0f
        firstOtherMs = -1L
        downs = 0
        cancels = 0
    }

    /**
     * 창이 받은 사건 하나. [toolTypes] · [majors] 는 포인터 순서대로, [downIndex] 는 새로 내려온 포인터(없으면 -1).
     * 획이 열려 있지 않으면 아무것도 하지 않는다.
     */
    @Synchronized
    fun note(tMs: Long, toolTypes: IntArray, majors: FloatArray, downIndex: Int, canceled: Boolean) {
        if (startMs < 0) return
        if (toolTypes.size > maxPc) maxPc = toolTypes.size
        if (canceled) cancels++
        for (k in toolTypes.indices) {
            val t = toolTypes[k]
            tools = tools or (1 shl (t.coerceIn(0, 7)))
            if (isPen(t)) continue
            if (firstOtherMs < 0) firstOtherMs = maxOf(tMs, startMs)
            val m = majors.getOrElse(k) { 0f }
            if (m.isFinite() && m > maxMaj) maxMaj = m
            if (k == downIndex) downs++
        }
    }

    /** 지금 열린 획의 창 기록. 획이 열려 있지 않으면 빈 맵. */
    @Synchronized
    fun fields(): Map<String, Any> {
        if (startMs < 0) return emptyMap()
        val out = linkedMapOf<String, Any>("wpc" to maxPc)
        val code = StringBuilder()
        for ((bit, c) in CODES) if (tools and (1 shl bit) != 0) code.append(c)
        if (code.isNotEmpty()) out["wtt"] = code.toString()
        out["wmaj"] = DiagSummary.r1(maxMaj)
        if (firstOtherMs >= 0) out["wat"] = firstOtherMs - startMs
        out["wdn"] = downs
        if (cancels > 0) out["wcx"] = cancels
        return out
    }

    private fun isPen(t: Int) = t == TOOL_STYLUS || t == TOOL_ERASER

    // MotionEvent.TOOL_TYPE_* 값(UNKNOWN 0 · FINGER 1 · STYLUS 2 · MOUSE 3 · ERASER 4 · PALM 5)
    private const val TOOL_STYLUS = 2
    private const val TOOL_ERASER = 4
    private val CODES = listOf(0 to 'u', 1 to 'f', 2 to 's', 3 to 'm', 4 to 'e', 5 to 'p')
}
