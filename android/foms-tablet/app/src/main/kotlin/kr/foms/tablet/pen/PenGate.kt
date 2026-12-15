package kr.foms.tablet.pen

import kotlin.math.hypot

/**
 * 펜 한 점. 안드로이드 MotionEvent 에서 호출부가 옮겨 담는다(이 파일은 안드로이드를 모른다).
 */
data class PenSample(
    val tMs: Long,
    val x: Float,
    val y: Float,
    val pressure: Float,
    val tool: PenTool,
)

/** 입력 도구. FINGER 는 호출부가 따로 다루며 PenGate 는 STYLUS · ERASER 만 받는다. */
enum class PenTool { STYLUS, ERASER, FINGER, UNKNOWN }

/**
 * 헛선 · 끝 끌림 판정 값 한 곳.
 *
 * 근거는 베이직탭 Max 진단 기록(2026-12-10, 표본 간격 4ms, 427획):
 * - 펜을 띄우면 HOVER 가 아니라 DOWN/MOVE/UP 이 오고 필압이 0.0256 · 0.0508 · 0.0728 · 0.0781 뿐이다.
 *   (뜬 채 10초 단계에 가짜 획 141개, 전부 최대 필압 0.0781 이하)
 * - 필압 단계는 0.0256, 0.0508, 0.0728, 0.0935, 0.1133, 0.1306 … 으로 띄엄띄엄이라
 *   0.0781 바로 위의 첫 단계 0.0935 가 갈림길이다. 문턱 0.09 는 가짜 최대(0.0781)보다 높고
 *   실제 약한 첫 단계(0.0935)보다 낮다.
 * - 실제로 쓴 획은 최대 필압이 0.2 이상이었다(0.09~0.2 사이로 끝난 획은 한 개도 없었다).
 * - 실제 획 끝에 0.09 미만 표본이 최대 49개, 약 42px 이어지고(끝 끌림), 시작에도 최대 15개 있다.
 * - 손바닥이 닿으면 획 중간에서 필압이 잠깐 꺼진다(한 획에 최대 38개, 약 236ms, 약 46px).
 *   그래서 중간에 끼인 약한 표본은 버리지 않고 보류했다가 되살아나면 그린다.
 */
data class PenGateConfig(
    /** 이 값 이상의 표본이 처음 나오면 획이 살아난다. 웹의 0.035 문턱은 헛선을 냈다. */
    val onThreshold: Float = 0.09f,
    /** 살아난 뒤 이 값 미만이면 바로 그리지 않고 보류한다. */
    val offThreshold: Float = 0.09f,
    /**
     * 획이 살아나기 전의 약한 표본을, 살아난 점에서 경로를 거슬러 이 거리(px) 안까지 같이 그린다.
     * 0 이면 살아난 점부터 그린다(기본).
     */
    val leadBackfillPx: Float = 0f,
    /**
     * onThreshold 를 넘은 뒤에도 이 값 이상 표본이 나와야 비로소 그린다(그 사이 표본은 모아 두었다 한꺼번에).
     * 12-15 운영 0.3.4: 펜을 띄운 채 2~4초 움직인 가짜 3획이 최대 필압 0.113 · 0.113 · 0.094 로 0.09 를 넘겨
     * 저장됐다(되살린 보류 301 · 312 표본). 같은 기록의 실제 획 31개는 최대 0.578 이상, 12-10 원자료 실제 획은
     * 전부 0.2 이상이고 0.09 → 0.2 까지 0~16ms. 사장님 승인(12-15 "둘 다").
     */
    val confirmThreshold: Float = 0.2f,
) {
    init {
        require(onThreshold > 0f && offThreshold > 0f) { "문턱은 0 보다 커야 합니다" }
        require(offThreshold <= onThreshold) { "끄는 문턱은 켜는 문턱보다 높을 수 없습니다" }
        require(leadBackfillPx >= 0f) { "leadBackfillPx 는 0 이상" }
        require(confirmThreshold >= onThreshold) { "확정 문턱은 켜는 문턱 이상" }
    }
}

/** 획이 끝났을 때의 판정. */
sealed class PenStrokeVerdict {
    /** 저장한다. points 는 이 획에서 그리기로 한 점 전부(순서대로). */
    data class Save(val points: List<PenSample>) : PenStrokeVerdict()

    /** 버린다. */
    data class Discard(val reason: Reason) : PenStrokeVerdict()

    enum class Reason { NEVER_ALIVE, CANCELED }
}

/** 합격 기준 로그용 누적 숫자. */
data class PenGateStats(
    val strokesSeen: Int = 0,
    val strokesSaved: Int = 0,
    /** 한 번도 살아나지 못해 통째로 버린 획(헛선). */
    val strokesDiscardedNeverAlive: Int = 0,
    val strokesCanceled: Int = 0,
    /** 헛선으로 버린 표본 수. */
    val neverAliveSamples: Int = 0,
    /** 저장한 획에서 살아나기 전이라 그리지 않은 표본 수. */
    val droppedLeadSamples: Int = 0,
    /** UP 까지 되살아나지 않아 버린 끝 보류 표본 수. */
    val droppedTailSamples: Int = 0,
    /** 버린 끝 보류의 길이 합(px). 마지막으로 그린 점부터 보류 끝까지의 경로 길이. */
    val droppedTailLengthPx: Float = 0f,
    /** 한 획에서 버린 끝 보류가 가장 길었을 때의 표본 수 · 길이. */
    val maxTailSamples: Int = 0,
    val maxTailLengthPx: Float = 0f,
    /** 중간에 끼었다가 되살아나 다시 그린 보류 표본 수(손바닥 눌림 등). */
    val revivedPendingSamples: Int = 0,
)

/**
 * 한 획(한 포인터의 DOWN~UP)의 표본을 하나씩 받아 "지금 그려도 되는 점"을 돌려준다.
 *
 * 계약: STYLUS · ERASER 표본만 받는다(FINGER 는 호출부가 따로 다룬다 — require 로 막는다).
 * 한 번에 한 획만 다룬다. 획이 끝나면([finish] · [cancel]) 상태가 비워지고 다음 표본이 새 획을 연다.
 *
 * 규칙
 * 1. 살아나기 전: 필압이 onThreshold 미만인 표본은 그리지 않는다(헛선 후보).
 * 2. 살아남: onThreshold 이상 표본이 처음 나오면 그 점부터 그린다(leadBackfillPx 가 0 일 때).
 * 3. 끝 끌림: 살아난 뒤 필압이 offThreshold 미만이면 보류에 쌓는다.
 *    다시 offThreshold 이상이 되면 보류를 그리고 이어 간다. UP 까지 안 오르면 보류는 버린다.
 * 4. 한 번도 살아나지 못한 획은 통째로 버린다.
 * 5. 확정: onThreshold 를 넘은 뒤 confirmThreshold 이상이 나올 때까지는 그리지 않고 모은다(후보).
 *    확정되면 후보 전부를 한꺼번에 내고, 끝까지 확정 안 되면 4 처럼 버린다(뜬 펜 가짜 획).
 */
class PenGate(private val config: PenGateConfig = PenGateConfig()) {
    private var alive = false
    private var active = false
    private val preAlive = ArrayList<PenSample>()
    private val candidate = ArrayList<PenSample>()
    private val pending = ArrayList<PenSample>()
    private val drawn = ArrayList<PenSample>()
    private var strokeSamples = 0

    private var stats = PenGateStats()

    /** 지금까지의 누적 통계. */
    fun stats(): PenGateStats = stats

    fun resetStats() {
        stats = PenGateStats()
    }

    /** 획이 열려 있는가(DOWN 을 받은 뒤 finish/cancel 전). */
    val isActive: Boolean get() = active

    /**
     * DOWN · MOVE 표본을 넣는다. 돌려주는 목록이 지금 그려도 되는 점들이다(0개 이상, 시간 순서).
     */
    fun accept(sample: PenSample): List<PenSample> {
        require(sample.tool == PenTool.STYLUS || sample.tool == PenTool.ERASER) {
            "PenGate 는 STYLUS/ERASER 만 받는다(받은 값: ${sample.tool}). FINGER 는 호출부가 따로 처리한다."
        }
        if (!active) {
            active = true
            stats = stats.copy(strokesSeen = stats.strokesSeen + 1)
        }
        strokeSamples++
        val out = ArrayList<PenSample>(1)
        if (!alive) {
            if (candidate.isEmpty() && sample.pressure < config.onThreshold) {
                preAlive += sample
            } else {
                candidate += sample
                if (sample.pressure >= config.confirmThreshold) {
                    alive = true
                    emitLeadBackfill(out, candidate.first())
                    out += candidate
                    candidate.clear()
                }
            }
        } else if (sample.pressure >= config.offThreshold) {
            if (pending.isNotEmpty()) {
                stats = stats.copy(revivedPendingSamples = stats.revivedPendingSamples + pending.size)
                out += pending
                pending.clear()
            }
            out += sample
        } else {
            pending += sample
        }
        drawn += out
        return out
    }

    /**
     * UP 에서 부른다. 획을 닫아 판정을 돌려준다.
     * 화면에 바로 그리는 쪽은 UP 표본도 먼저 [accept] 에 넣어 그릴 점을 받고, 그다음 인자 없이 부른다.
     * 편의로 UP 표본을 여기에 넘기면 같은 규칙으로 처리해 저장 목록에만 넣는다(그릴 점은 돌려주지 않는다).
     */
    fun finish(up: PenSample? = null): PenStrokeVerdict {
        if (up != null) accept(up)
        if (!active) {
            return PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.NEVER_ALIVE)
        }
        val verdict: PenStrokeVerdict
        if (!alive) {
            stats = stats.copy(
                strokesDiscardedNeverAlive = stats.strokesDiscardedNeverAlive + 1,
                neverAliveSamples = stats.neverAliveSamples + strokeSamples,
            )
            verdict = PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.NEVER_ALIVE)
        } else {
            var tailPx = 0f
            if (pending.isNotEmpty()) {
                tailPx = pathLength(drawn.last(), pending)
            }
            stats = stats.copy(
                strokesSaved = stats.strokesSaved + 1,
                droppedLeadSamples = stats.droppedLeadSamples + preAlive.size - leadBackfilled,
                droppedTailSamples = stats.droppedTailSamples + pending.size,
                droppedTailLengthPx = stats.droppedTailLengthPx + tailPx,
                maxTailSamples = maxOf(stats.maxTailSamples, pending.size),
                maxTailLengthPx = maxOf(stats.maxTailLengthPx, tailPx),
            )
            verdict = PenStrokeVerdict.Save(ArrayList(drawn))
        }
        reset()
        return verdict
    }

    /** ACTION_CANCEL(손바닥 거부 등). 획을 통째로 버린다. */
    fun cancel(): PenStrokeVerdict {
        if (active) {
            stats = stats.copy(strokesCanceled = stats.strokesCanceled + 1)
        }
        reset()
        return PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.CANCELED)
    }

    private var leadBackfilled = 0

    private fun emitLeadBackfill(out: MutableList<PenSample>, alivePoint: PenSample) {
        leadBackfilled = 0
        if (config.leadBackfillPx <= 0f || preAlive.isEmpty()) return
        var dist = 0f
        var next = alivePoint
        var from = preAlive.size
        while (from > 0) {
            val prev = preAlive[from - 1]
            dist += hypot(next.x - prev.x, next.y - prev.y)
            if (dist > config.leadBackfillPx) break
            from--
            next = prev
        }
        for (i in from until preAlive.size) out += preAlive[i]
        leadBackfilled = preAlive.size - from
    }

    private fun pathLength(start: PenSample, rest: List<PenSample>): Float {
        var len = 0f
        var prev = start
        for (p in rest) {
            len += hypot(p.x - prev.x, p.y - prev.y)
            prev = p
        }
        return len
    }

    private fun reset() {
        alive = false
        active = false
        preAlive.clear()
        candidate.clear()
        pending.clear()
        drawn.clear()
        strokeSamples = 0
        leadBackfilled = 0
    }
}
