package kr.foms.tablet.diag

/**
 * 획 요약을 모아 두었다가 웹으로 넘기는 줄(메모리에만 있다). 진단 화면 요약과 앱 잉크 요약이 같은 줄을 탄다.
 *
 * - 2,000획까지 들고, 넘치면 가장 오래된 것부터 버린다.
 * - [take] 한 번에 20획까지, 앞 묶음에서 2초가 지나야 다음 묶음을 내준다.
 * - 서버로 바로 보내지 않는다(CSRF 토큰이 없다). 늘 웹(InkBridge → `t:'diag'`)을 거친다.
 *
 * 시간은 부르는 쪽이 넘긴다(시험에서 그대로 돌린다).
 */
open class DiagQueueCore(
    val cap: Int = CAP,
    val batch: Int = DiagRules.MAX_BATCH,
    val gapMs: Long = GAP_MS,
) {
    private val q = ArrayDeque<Map<String, Any?>>()
    private var lastTakeMs: Long? = null

    /** 웹으로 넘긴 획 수. */
    var sent: Long = 0
        @Synchronized get
        private set

    /** 넘쳐서 버린 획 수. */
    var dropped: Long = 0
        @Synchronized get
        private set

    /** 규칙(DiagRules)을 어겨 넣지 않은 획 수. */
    var rejected: Long = 0
        @Synchronized get
        private set

    /** 아직 남은 획 수. */
    val remaining: Int
        @Synchronized get() = q.size

    /** 획이 들어오면 부른다(다리가 보내기를 깨우는 데 쓴다). 넣은 스레드에서 불린다. */
    @Volatile
    var onAdded: (() -> Unit)? = null

    /** 요약 하나를 넣는다. 규칙에 맞지 않으면 넣지 않고 false. */
    fun add(summary: Map<String, Any?>): Boolean {
        synchronized(this) {
            if (!DiagRules.valid(summary)) {
                rejected++
                return false
            }
            if (q.size >= cap) {
                q.removeFirst()
                dropped++
            }
            q.addLast(summary)
        }
        onAdded?.invoke()
        return true
    }

    /** 다음 묶음까지 기다릴 ms. 0 이면 지금 보낼 수 있고, -1 이면 보낼 것이 없다. */
    @Synchronized
    fun waitMs(nowMs: Long): Long {
        if (q.isEmpty()) return -1
        val last = lastTakeMs ?: return 0
        return (gapMs - (nowMs - last)).coerceAtLeast(0)
    }

    /** 지금 보낼 묶음(20획까지). 비었거나 앞 묶음에서 2초가 안 지났으면 null. 꺼낸 획은 보낸 것으로 센다. */
    @Synchronized
    fun take(nowMs: Long): List<Map<String, Any?>>? {
        if (waitMs(nowMs) != 0L) return null
        val n = minOf(batch, q.size)
        val out = ArrayList<Map<String, Any?>>(n)
        repeat(n) { out += q.removeFirst() }
        lastTakeMs = nowMs
        sent += n
        return out
    }

    companion object {
        const val CAP = 2000
        const val GAP_MS = 2000L
    }
}

/** 앱 하나에 하나뿐인 줄. 진단 화면(MainActivity)과 ERP 화면(ShellActivity)이 함께 쓴다. */
object DiagQueue : DiagQueueCore()
