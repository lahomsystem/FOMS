package kr.foms.tablet.rec

/** 녹화기가 읽는 시계. 시험에서 바꿔 끼운다. */
interface RecClock {
    /** 기기가 켜진 뒤 ms(SystemClock.uptimeMillis). MotionEvent 시각과 같은 시계. */
    fun uptimeMs(): Long

    /** 벽시계 epoch ms. */
    fun epochMs(): Long
}

/**
 * 녹화 한 번의 줄 보관소. 안드로이드를 모른다(정수만 받는다) — JVM 시험이 그대로 돌린다.
 *
 * 미리 잡은 IntArray(줄 [capacityRows] × [RecFormat.STRIDE])에만 쓴다. 쓰는 길(beginEvent · putPointer · mark)은 할당이 없다.
 * 쓰기 · 멈추기는 모두 UI 스레드. 멈춘 뒤에는 [snapshot] 으로 다른 스레드가 읽는다(멈춤 뒤 [buf] 는 바뀌지 않는다).
 * 스스로 꺼짐: [maxS] 초가 지났거나 줄이 모자라면 [stop]("time" · "full").
 */
class RecCore(
    private val clock: RecClock,
    val capacityRows: Int = RecFormat.MAX_ROWS,
) {
    @Volatile
    var on = false
        private set

    var sid = ""
        private set
    var why = ""
        private set
    var rows = 0
        private set
    var events = 0
        private set

    /** 멈출 때(사용자 · 시간 · 가득) 한 번 부른다. 쓰던 스레드에서 불린다. */
    var onStopped: ((RecCore) -> Unit)? = null

    private var buf = IntArray(0)
    private var baseUp = 0L
    private var startEpoch = 0L
    private var maxMs = 0L
    private var endMs = 0L
    private var meta = RecMeta(0, 0, 0, 0)
    private var curSeq = 0

    /** 시작. 줄 칸을 여기서 한 번에 잡는다. [maxS] 는 이미 한도 안으로 맞춘 값. */
    fun start(maxS: Int, meta: RecMeta, sid: String) {
        buf = IntArray(capacityRows * RecFormat.STRIDE)
        rows = 0
        events = 0
        curSeq = 0
        why = ""
        this.sid = sid
        this.meta = meta
        baseUp = clock.uptimeMs()
        startEpoch = clock.epochMs()
        maxMs = maxS * 1000L
        endMs = 0L
        on = true
    }

    /** 켜진 동안 지난 ms, 멈춘 뒤에는 녹화 길이. */
    fun elapsedMs(): Long = if (on) clock.uptimeMs() - baseUp else endMs

    /** 시간이 다 됐으면 멈춘다. 멈췄으면 true. 사건이 안 올 때도 1초마다 불러 준다. */
    fun checkTime(): Boolean {
        if (!on) return false
        if (clock.uptimeMs() - baseUp < maxMs) return false
        stop(RecFormat.WHY_TIME)
        return true
    }

    fun stop(why: String) {
        if (!on) return
        endMs = clock.uptimeMs() - baseUp
        this.why = why
        on = false
        onStopped?.invoke(this)
    }

    private fun rel(t: Long): Int = (t - baseUp).coerceIn(Int.MIN_VALUE.toLong(), Int.MAX_VALUE.toLong()).toInt()

    /**
     * 사건 하나의 E 줄을 적고 뒤따를 P 줄 자리까지 잡는다. 시간이 다 됐거나 자리가 모자라면 아무것도 안 쓰고 멈춘 뒤 false.
     * 돌려준 true 면 이어서 (표본 × 포인터) 만큼 [putPointer] 를 불러야 한다.
     */
    fun beginEvent(
        layer: Int,
        eventTime: Long,
        downTime: Long,
        action: Int,
        actionIndex: Int,
        pointerCount: Int,
        historySize: Int,
        flags: Int,
        source: Int,
        deviceId: Int,
        buttonState: Int,
        classification: Int,
    ): Boolean {
        if (!on) return false
        val now = clock.uptimeMs()
        if (now - baseUp >= maxMs) {
            stop(RecFormat.WHY_TIME)
            return false
        }
        val need = 1 + pointerCount * (historySize + 1)
        if (rows + need > capacityRows) {
            stop(RecFormat.WHY_FULL)
            return false
        }
        curSeq = ++events
        val o = rows++ * RecFormat.STRIDE
        val b = buf
        b[o] = RecFormat.KIND_E
        b[o + 1] = curSeq
        b[o + 2] = layer
        b[o + 3] = rel(now)
        b[o + 4] = rel(eventTime)
        b[o + 5] = rel(downTime)
        b[o + 6] = action
        b[o + 7] = actionIndex
        b[o + 8] = pointerCount
        b[o + 9] = historySize
        b[o + 10] = flags
        b[o + 11] = source
        b[o + 12] = deviceId
        b[o + 13] = buttonState
        b[o + 14] = classification
        return true
    }

    /** P 줄 하나. [xBits] [yBits] [pBits] 는 floatToRawIntBits, 나머지 실수는 ×1000 반올림한 정수. */
    fun putPointer(
        sampleIndex: Int,
        sampleTime: Long,
        pointerId: Int,
        toolType: Int,
        xBits: Int,
        yBits: Int,
        pBits: Int,
        size: Int,
        touchMajor: Int,
        touchMinor: Int,
        toolMajor: Int,
        toolMinor: Int,
        orientation: Int,
        distance: Int,
        tilt: Int,
        rawX: Int,
        rawY: Int,
    ) {
        if (rows >= capacityRows) return
        val o = rows++ * RecFormat.STRIDE
        val b = buf
        b[o] = RecFormat.KIND_P
        b[o + 1] = curSeq
        b[o + 2] = sampleIndex
        b[o + 3] = rel(sampleTime)
        b[o + 4] = pointerId
        b[o + 5] = toolType
        b[o + 6] = xBits
        b[o + 7] = yBits
        b[o + 8] = pBits
        b[o + 9] = size
        b[o + 10] = touchMajor
        b[o + 11] = touchMinor
        b[o + 12] = toolMajor
        b[o + 13] = toolMinor
        b[o + 14] = orientation
        b[o + 15] = distance
        b[o + 16] = tilt
        b[o + 17] = rawX
        b[o + 18] = rawY
    }

    /** M 줄 하나(앱 판단 · 차례 표시). */
    fun mark(code: Int, a: Int, b: Int) {
        if (!on) return
        val now = clock.uptimeMs()
        if (now - baseUp >= maxMs) {
            stop(RecFormat.WHY_TIME)
            return
        }
        if (rows >= capacityRows) {
            stop(RecFormat.WHY_FULL)
            return
        }
        val o = rows++ * RecFormat.STRIDE
        val arr = buf
        arr[o] = RecFormat.KIND_M
        arr[o + 1] = rel(now)
        arr[o + 2] = events
        arr[o + 3] = code
        arr[o + 4] = a
        arr[o + 5] = b
    }

    /** 멈춘 뒤의 읽기 전용 모습. */
    fun snapshot(): RecSnapshot {
        check(!on) { "멈추기 전에는 snapshot 을 못 만든다" }
        return RecSnapshot(RecFormat.header(meta, startEpoch), buf, rows)
    }

    /** 조각을 다 만든 뒤 줄 칸을 놓는다(메모리). */
    fun release() {
        buf = IntArray(0)
    }
}
