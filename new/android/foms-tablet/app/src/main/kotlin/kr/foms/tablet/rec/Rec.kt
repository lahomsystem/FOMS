package kr.foms.tablet.rec

import android.view.MotionEvent

/** 앱이 쓰는 진짜 시계. */
object AndroidRecClock : RecClock {
    override fun uptimeMs(): Long = android.os.SystemClock.uptimeMillis()
    override fun epochMs(): Long = System.currentTimeMillis()
}

/** 다리에 알려 줄 지금 모습. */
data class RecState(val on: Boolean, val sid: String, val rows: Int, val ms: Long, val chunks: Int, val why: String)

/**
 * 0.4.2 펜 점 단위 녹화(설계서 docs/specs/2026-12-20-tablet-pen-raw-recording_SPEC.md). 글 형식은 [RecFormat].
 *
 * 평소엔 꺼져 있다. 꺼진 동안의 비용은 [on] 읽기 하나(touch · generic · mark 맨 앞).
 * 웹이 다리(InkBridge)로 켜면 ShellActivity · MainActivity 의 dispatch 고리가 사건을 적고, InkOverlay 가 [mark] 로 판단을 적는다.
 * 멈추면(사용자 · 시간 · 가득) 다른 스레드에서 글로 바꿔 gzip → base64 조각으로 메모리에 두고, 웹이 [pull] 로 하나씩 가져간다.
 *
 * 쓰는 쪽(touch · generic · mark · start · stop · tick)은 UI 스레드에서만 부른다.
 */
object Rec {
    /** 켜져 있는가. 꺼져 있으면 고리는 이것 하나만 읽고 돌아간다. */
    @JvmField
    @Volatile
    var on = false

    /** 시험에서 바꿔 끼운다. */
    var clock: RecClock = AndroidRecClock
    var capacityRows = RecFormat.MAX_ROWS
    var executor: (Runnable) -> Unit = { r -> Thread(r, "rec-build").apply { isDaemon = true }.start() }
    var sidGen: () -> String = ::randomSid

    interface Listener {
        /** 멈췄다(사용자 · 시간 · 가득). 멈춘 스레드에서 불린다 — 오래 걸리는 일은 넘기지 말 것. */
        fun onStopped()

        /** 조각이 다 만들어졌다. 만든 스레드(배경)에서 불린다. */
        fun onChunksReady()
    }

    @Volatile
    var listener: Listener? = null

    /** start · 조각 올리기가 서로 엇갈리지 않게 묶는 자물쇠. */
    private val lock = Any()

    @Volatile
    private var core: RecCore? = null

    /** 방금 멈춘 녹화의 조각을 아직 만드는 중이다. 이 동안 새 녹화는 받지 않는다. */
    @Volatile
    private var building = false

    @Volatile
    private var chunks: List<RecChunk> = emptyList()

    /** 조각 만들기가 던진 예외 이름(없으면 빈 글자). 상태 점검용. */
    @Volatile
    var buildError = ""
        private set

    // ── 다리가 쓰는 길 ──

    /**
     * 켠다. 이미 켜져 있거나 앞 녹화의 조각을 만드는 중이면 아무것도 안 하고 false(방금 멈춘 녹화를 버리지 않는다).
     * 앞 녹화의 조각은 새로 켜질 때 여기서 버린다.
     */
    fun start(maxS: Int, meta: RecMeta): Boolean {
        synchronized(lock) {
            if (on || building) return false
            val c = RecCore(clock, capacityRows)
            c.onStopped = ::handleStopped
            chunks = emptyList()
            buildError = ""
            core = c
            c.start(clampMaxS(maxS), meta, sidGen())
            on = true
            return true
        }
    }

    fun stop() {
        core?.stop(RecFormat.WHY_USER)
    }

    /** 1초마다 불러 사건이 없어도 시간 제한이 지켜지게 한다. */
    fun tick() {
        core?.checkTime()
    }

    /** 띠의 [다음]. 1..9 만 M 줄로 적는다. */
    fun step(n: Int) {
        if (n in 1..9) mark(RecFormat.MK_STEP, n, 0)
    }

    fun state(): RecState {
        val c = core ?: return RecState(false, "", 0, 0L, 0, "")
        return RecState(c.on, c.sid, c.rows, c.elapsedMs(), chunks.size, c.why)
    }

    fun pull(seq: Int): RecChunk? = chunks.getOrNull(seq)

    /** 다 보낸 뒤 조각을 지운다. */
    fun drop() {
        chunks = emptyList()
    }

    private fun handleStopped(c: RecCore) {
        synchronized(lock) {
            if (c !== core) return
            on = false
            building = true
        }
        listener?.onStopped()
        try {
            executor(Runnable { buildChunks(c) })
        } catch (e: Throwable) {
            synchronized(lock) { if (c === core) building = false }
            throw e
        }
    }

    private fun buildChunks(c: RecCore) {
        var err = ""
        val list = try {
            RecChunker.build(c.sid, c.snapshot())
        } catch (e: Exception) {
            err = e.javaClass.simpleName
            emptyList()
        }
        c.release()
        val published = synchronized(lock) {
            if (c === core) {
                if (err.isNotEmpty()) buildError = err
                chunks = list
                building = false
                true
            } else {
                false
            }
        }
        if (published) listener?.onChunksReady()
    }

    // ── 고리 ──

    /** Activity.dispatchTouchEvent 맨 앞(super 앞). */
    fun touch(ev: MotionEvent) {
        if (!on) return
        record(ev, RecFormat.LAYER_TOUCH)
    }

    /** Activity.dispatchGenericMotionEvent 맨 앞(super 앞). */
    fun generic(ev: MotionEvent) {
        if (!on) return
        record(ev, RecFormat.LAYER_GENERIC)
    }

    /** 앱 판단 한 줄. 꺼져 있으면 아무것도 안 한다. 코드는 [RecFormat] 의 MK_*. */
    fun mark(code: Int, a: Int, b: Int) {
        if (!on) return
        core?.mark(code, a, b)
    }

    private fun record(ev: MotionEvent, layer: Int) {
        val c = core ?: return
        RecMotion.record(c, ev, layer)
    }

    fun clampMaxS(v: Int): Int = if (v <= 0) RecFormat.DEFAULT_MAX_S else v.coerceAtMost(RecFormat.LIMIT_MAX_S)

    private const val SID_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789"

    private fun randomSid(): String {
        val r = java.util.Random(System.nanoTime() xor System.currentTimeMillis())
        return String(CharArray(12) { SID_CHARS[r.nextInt(SID_CHARS.length)] })
    }

    /** 시험용: 상태를 처음으로. */
    fun resetForTest() {
        on = false
        building = false
        core = null
        chunks = emptyList()
        buildError = ""
        listener = null
        clock = AndroidRecClock
        capacityRows = RecFormat.MAX_ROWS
        executor = { r -> Thread(r, "rec-build").apply { isDaemon = true }.start() }
        sidGen = ::randomSid
    }
}
