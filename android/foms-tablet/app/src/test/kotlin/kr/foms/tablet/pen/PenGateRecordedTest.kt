package kr.foms.tablet.pen

import kotlin.math.hypot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 베이직탭 Max 진단 기록(2026-12-10)으로 PenGate 를 돌려 본다.
 * 기록 칸: phase,t_ms,action,pointer_id,tool,x,y,pressure
 */
class PenGateRecordedTest {
    private class Stroke(val phase: String, val samples: List<PenSample>) {
        val maxPressure: Float get() = samples.maxOf { it.pressure }
        val real: Boolean get() = maxPressure >= 0.2f
    }

    private val cfg = PenGateConfig()

    private fun loadStrokes(): List<Stroke> {
        val stream = checkNotNull(javaClass.classLoader!!.getResourceAsStream("pen/max_20261210.csv")) {
            "시험 자료 pen/max_20261210.csv 없음"
        }
        val lines = stream.bufferedReader(Charsets.UTF_8).readLines().drop(1).filter { it.isNotBlank() }
        val strokes = ArrayList<Stroke>()
        var cur: MutableList<PenSample>? = null
        var curPhase = ""
        for (line in lines) {
            val c = line.split(',')
            if (c[4] != "STYLUS") continue // 손바닥(FINGER)은 호출부 몫
            val sample = PenSample(c[1].toLong(), c[5].toFloat(), c[6].toFloat(), c[7].toFloat(), PenTool.STYLUS)
            when (c[2]) {
                "DOWN" -> { cur = mutableListOf(sample); curPhase = c[0] }
                else -> {
                    val list = checkNotNull(cur) { "DOWN 없이 ${c[2]}" }
                    list += sample
                    if (c[2] == "UP") {
                        strokes += Stroke(curPhase, list)
                        cur = null
                    }
                }
            }
        }
        assertTrue("끝나지 않은 획이 남음", cur == null)
        return strokes
    }

    /**
     * 획 하나를 PenGate 에 넣어 판정을 돌려준다. 12-17 부터 다시 누르면 한 획이 여러 조각으로 끊길 수 있다 —
     * 조각마다 실시간으로 그리라고 한 점과 저장 목록이 같은지 보고, 마지막 조각이 버려졌으면 앞 조각의 저장을 돌려준다.
     */
    private fun feed(gate: PenGate, stroke: Stroke): PenStrokeVerdict {
        var live = ArrayList<PenSample>()
        var lastSaved: PenStrokeVerdict.Save? = null
        for (p in stroke.samples) {
            val out = gate.accept(p)
            val cut = gate.lastCut
            if (cut != null) {
                // 실시간으로 그리라고 한 점 목록과 저장 목록이 같아야 한다(끊긴 앞 조각)
                assertEquals(live, cut.points)
                lastSaved = cut
                live = ArrayList()
            }
            live += out
        }
        val verdict = gate.finish()
        if (verdict is PenStrokeVerdict.Save) {
            assertEquals(live, verdict.points)
            return verdict
        }
        assertTrue(live.isEmpty())
        return lastSaved ?: verdict
    }

    private fun byPhase(strokes: List<Stroke>): Map<String, List<Stroke>> = strokes.groupBy { it.phase }

    @Test
    fun 단계별_저장_버림_숫자를_세고_빠짐_없음을_확인한다() {
        val all = loadStrokes()
        val phases = byPhase(all)
        assertEquals(5, phases.size)
        val sb = StringBuilder("\n[PenGate 단계별] 단계 | 획 | 저장 | 버림 | 실제획(>=0.2) | 실제획 버림 | 중간(0.09~0.2) | 끝꼬리 버린 표본 | 끝꼬리 px\n")
        var midTotal = 0
        for ((phase, strokes) in phases) {
            val gate = PenGate(cfg)
            var saved = 0
            var realDropped = 0
            for (st in strokes) {
                val v = feed(gate, st)
                if (v is PenStrokeVerdict.Save) {
                    saved++
                    // 끝 꼬리가 잘려 마지막 저장 점은 OFF 이상, 첫 점은 ON 이상
                    assertTrue(v.points.last().pressure >= cfg.offThreshold)
                    assertTrue(v.points.first().pressure >= cfg.onThreshold)
                } else if (st.real) {
                    realDropped++
                }
                // 헛선(최대 필압 < ON)은 전부 버린다
                if (st.maxPressure < cfg.onThreshold) assertTrue(v is PenStrokeVerdict.Discard)
            }
            assertEquals("실제 획이 빠짐: $phase", 0, realDropped)
            val mid = strokes.count { it.maxPressure >= cfg.onThreshold && !it.real }
            midTotal += mid
            val stt = gate.stats()
            sb.append("$phase | ${strokes.size} | $saved | ${strokes.size - saved} | ${strokes.count { it.real }} | $realDropped | $mid | ${stt.droppedTailSamples} (최대 ${stt.maxTailSamples}) | ${"%.1f".format(stt.droppedTailLengthPx)} (최대 ${"%.1f".format(stt.maxTailLengthPx)})\n")
        }
        println(sb)
        println("[PenGate] 실제 획인데 최대 필압 0.09~0.2 사이인 획 = $midTotal")
    }

    @Test
    fun 뜬_채_10초_단계의_획은_전부_버린다() {
        val strokes = byPhase(loadStrokes()).getValue("뜬 채 10초")
        assertEquals(141, strokes.size)
        val gate = PenGate(cfg)
        var saved = 0
        for (st in strokes) if (feed(gate, st) is PenStrokeVerdict.Save) saved++
        println("[PenGate] 뜬 채 10초: 획 ${strokes.size}, 저장 $saved, 버림 ${gate.stats().strokesDiscardedNeverAlive}")
        assertEquals(0, saved)
        assertEquals(141, gate.stats().strokesDiscardedNeverAlive)
    }

    @Test
    fun 되살리기_거리를_주면_손날_대고_쓰기_실제_획은_하나도_안_버리고_중간_약한_구간도_다시_그린다() {
        // 12-16 까지의 기본 동작. 12-17 부터 기본은 끊기(reviveMaxPx 0)라서, 되살리기 길이 살아 있는지
        // (ERP 에서 revive_px 를 올리면 옛날처럼 이어지는지) 윗한도 400px 로 돌려 본다.
        val strokes = byPhase(loadStrokes()).getValue("손날 대고 쓰기")
        val gate = PenGate(PenGateConfig(reviveMaxPx = PenGateConfig.MAX_REVIVE_PX))
        var saved = 0
        var discarded = 0
        var realCount = 0
        var gapStrokes = 0
        var weakInGaps = 0
        var longestMs = 0L
        var longestPx = 0f
        var longestSamples = 0
        for (st in strokes) {
            val v = feed(gate, st)
            if (v is PenStrokeVerdict.Save) saved++ else discarded++
            if (!st.real) continue
            realCount++
            assertTrue("실제 획을 버림", v is PenStrokeVerdict.Save)
            val points = (v as PenStrokeVerdict.Save).points
            val p = st.samples
            val first = p.indexOfFirst { it.pressure >= cfg.onThreshold }
            val last = p.indexOfLast { it.pressure >= cfg.offThreshold }
            // 살아난 첫 점부터 마지막 OFF 이상 점까지 전부(약한 구간 포함), 개수 · 내용이 같다
            assertEquals(p.subList(first, last + 1), points)
            // 중간에 끼인 약한 구간
            var i = first
            var hadGap = false
            while (i <= last) {
                if (p[i].pressure < cfg.offThreshold) {
                    var j = i
                    while (p[j].pressure < cfg.offThreshold) j++
                    val a = i - 1
                    var px = 0f
                    for (k in a until j) px += hypot(p[k + 1].x - p[k].x, p[k + 1].y - p[k].y)
                    val ms = p[j].tMs - p[a].tMs
                    weakInGaps += j - i
                    hadGap = true
                    if (ms > longestMs) { longestMs = ms; longestPx = px; longestSamples = j - i }
                    i = j
                } else i++
            }
            if (hadGap) gapStrokes++
        }
        val stt = gate.stats()
        println("[PenGate] 손날 대고 쓰기: 획 ${strokes.size}, 저장 $saved, 버림 $discarded, 실제 획 $realCount (버림 0)")
        println("[PenGate] 손날: 중간에 약한 구간이 끼인 실제 획 $gapStrokes 개, 약한 표본 합계 $weakInGaps 개, 가장 긴 구간 ${longestMs}ms / ${"%.1f".format(longestPx)}px / ${longestSamples}표본, 다시 그린 보류 표본 ${stt.revivedPendingSamples}")
        assertEquals(24, realCount)
        assertEquals(24, saved)
        assertEquals(124, discarded)
        assertEquals(weakInGaps, stt.revivedPendingSamples)
    }

    @Test
    fun 기본값이면_손날_구간에서_끊겨도_실제_획은_하나도_안_버린다() {
        // 12-17 기본(끊기): 실제 획마다 앞 조각 · 뒤 조각 가운데 적어도 하나는 저장되고, 저장된 점은 실제 점 순서 그대로다.
        val strokes = byPhase(loadStrokes()).getValue("손날 대고 쓰기")
        val gate = PenGate(cfg)
        var realCount = 0
        var pieces = 0
        for (st in strokes) {
            val saves = ArrayList<PenStrokeVerdict.Save>()
            for (p in st.samples) {
                gate.accept(p)
                gate.lastCut?.let { saves += it }
            }
            (gate.finish() as? PenStrokeVerdict.Save)?.let { saves += it }
            if (!st.real) continue
            realCount++
            assertTrue("실제 획을 버림", saves.isNotEmpty())
            pieces += saves.size
            val all = saves.flatMap { it.points }
            val idx = all.map { st.samples.indexOf(it) }
            assertTrue("저장 점이 실제 점에 없거나 순서가 바뀜", idx.all { it >= 0 } && idx == idx.sorted())
        }
        println("[PenGate] 기본(끊기) 손날: 실제 획 $realCount, 저장 조각 $pieces, 끊은 수 ${gate.stats().strokesCut}")
        assertEquals(24, realCount)
        assertEquals(0, gate.stats().revivedPendingSamples)
    }

    @Test
    fun 실제_획_사이_짧은_가짜_획과_획_끊김을_센다() {
        val all = loadStrokes()
        val sb = StringBuilder("\n[획 끊김] 단계 | 실제 획 UP 뒤 300ms 안에 실제 획 DOWN | 그 가운데 사이에 가짜 획이 낀 것 | 두 점 거리 30px 이하 | 사이 가짜 획 평균 길이 ms\n")
        var total = 0
        for ((phase, strokes) in byPhase(all)) {
            var n = 0
            var withFake = 0
            var near = 0
            val fakeMs = ArrayList<Long>()
            var prevReal: Int? = null
            for ((idx, st) in strokes.withIndex()) {
                if (!st.real) continue
                val pr = prevReal
                if (pr != null) {
                    val a = strokes[pr].samples.last()
                    val b = st.samples.first()
                    if (b.tMs - a.tMs in 0..300) {
                        n++
                        if (idx - pr > 1) {
                            withFake++
                            for (k in pr + 1 until idx) fakeMs += strokes[k].samples.last().tMs - strokes[k].samples.first().tMs
                        }
                        if (hypot(b.x - a.x, b.y - a.y) <= 30f) near++
                    }
                }
                prevReal = idx
            }
            total += n
            val avg = if (fakeMs.isEmpty()) 0 else fakeMs.sum() / fakeMs.size
            sb.append("$phase | $n | $withFake | $near | $avg\n")
        }
        println(sb)
        println("[획 끊김] 합계 $total")
        assertTrue(total >= 0)
    }
}
