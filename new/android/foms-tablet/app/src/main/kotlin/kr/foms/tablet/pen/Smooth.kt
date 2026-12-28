package kr.foms.tablet.pen

/**
 * 펜 점 다듬기 — 마지막 [Smooth.N] 개 점의 평균으로 그린다. 이 파일은 안드로이드를 모른다(시험에서 그대로 돌린다).
 *
 * 까닭(12-15): 베이직탭 Max 펜은 좌표를 기기 px 1칸 단위로만 준다(12-10 원자료의 가장 작은 걸음 0.999 · 1.0).
 * 사장님이 작게 쓴 획은 크기가 3~12px 라 받은 점을 그대로 이으면 계단처럼 꺾인다.
 * 12-10 원자료(보통 획 · 손날 대고 쓰기 40획)에서 잰 값: 꺾임(2차 차이 평균) 0.95 → N=3 일 때 0.33,
 * 뒤처짐은 표본 간격 4ms 기준 약 4ms(작게 쓰는 빠르기 0.05~0.15px/ms 에서 0.2~0.6px).
 *
 * 젖은 선 · 저장 점 · PC 화면이 모두 이 다듬은 점을 쓰므로 셋이 같다.
 * 첫 점은 그대로(획이 펜 댄 자리에서 시작), 펜을 떼면 [drain] 이 마지막 실제 점까지 채운다(획이 짧아지지 않음).
 */
object Smooth {
    const val N = 3
}

class Smoother(private val n: Int = Smooth.N) {
    private val xs = FloatArray(n)
    private val ys = FloatArray(n)
    private var count = 0
    private var head = 0
    private var last: PenSample? = null

    fun reset() {
        count = 0
        head = 0
        last = null
    }

    /** 실제 점 하나를 넣고 그릴 점을 돌려준다(시각 · 필압은 실제 점 그대로). */
    fun add(p: PenSample): PenSample {
        push(p.x, p.y)
        last = p
        return p.copy(x = xs.sumOf(count) / count, y = ys.sumOf(count) / count)
    }

    /** 펜을 뗄 때: 창을 마지막 실제 점으로 채워 가며 낸 점들. 맨 끝 점 = 마지막 실제 점. */
    fun drain(): List<PenSample> {
        val end = last ?: return emptyList()
        val out = ArrayList<PenSample>(n - 1)
        var px = xs.sumOf(count) / count
        var py = ys.sumOf(count) / count
        repeat(n - 1) {
            push(end.x, end.y)
            val x = if (count == n && it == n - 2) end.x else xs.sumOf(count) / count
            val y = if (count == n && it == n - 2) end.y else ys.sumOf(count) / count
            if (x != px || y != py) out += end.copy(x = x, y = y)
            px = x
            py = y
        }
        return out
    }

    private fun push(x: Float, y: Float) {
        xs[head] = x
        ys[head] = y
        head = (head + 1) % n
        if (count < n) count++
    }

    private fun FloatArray.sumOf(k: Int): Float {
        var s = 0f
        for (i in 0 until k) s += this[i]
        return s
    }
}
