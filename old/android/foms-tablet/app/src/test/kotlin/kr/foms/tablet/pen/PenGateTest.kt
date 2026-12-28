package kr.foms.tablet.pen

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** 손으로 만든 짧은 사례. 값은 모두 PenGateConfig 기본(0.09)을 기준으로 한다. */
class PenGateTest {
    private fun s(t: Long, x: Float, p: Float, tool: PenTool = PenTool.STYLUS) =
        PenSample(t, x, 0f, p, tool)

    /** 한 획을 흘려 넣고 (그리라고 한 점 목록 이어 붙임, 판정) 을 돌려준다. 마지막 표본이 UP. */
    private fun run(gate: PenGate, vararg samples: PenSample): Pair<List<PenSample>, PenStrokeVerdict> {
        val drawnLive = ArrayList<PenSample>()
        for (sample in samples) drawnLive += gate.accept(sample)
        return drawnLive to gate.finish()
    }

    @Test
    fun 한번도_안_살아난_획은_통째로_버린다() {
        val gate = PenGate()
        val (live, verdict) = run(
            gate,
            s(0, 0f, 0.0256f), s(4, 1f, 0.0508f), s(8, 2f, 0.0728f), s(12, 3f, 0.0781f),
        )
        assertTrue(live.isEmpty())
        assertEquals(PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.NEVER_ALIVE), verdict)
        val st = gate.stats()
        assertEquals(1, st.strokesDiscardedNeverAlive)
        assertEquals(4, st.neverAliveSamples)
        assertEquals(0, st.strokesSaved)
    }

    @Test
    fun 살아나기_전_표본은_안_그리고_살아난_점부터_그린다() {
        val gate = PenGate()
        val (live, verdict) = run(
            gate,
            s(0, 0f, 0.03f), s(4, 1f, 0.05f), s(8, 2f, 0.12f), s(12, 3f, 0.3f),
        )
        assertEquals(listOf(2f, 3f), live.map { it.x })
        assertEquals(listOf(2f, 3f), (verdict as PenStrokeVerdict.Save).points.map { it.x })
        assertEquals(2, gate.stats().droppedLeadSamples)
    }

    @Test
    fun 되살리기_거리_안이면_보류했다가_되살아나면_보류까지_그린다() {
        // 12-16 까지의 기본 동작. 12-17 부터 기본은 끊기라서 reviveMaxPx 를 줘야 이 길을 탄다.
        // 보류 경로 0 → 10 → 20 → 30 = 30px 이 40 안이다.
        val gate = PenGate(PenGateConfig(reviveMaxPx = 40f))
        val a = gate.accept(s(0, 0f, 0.3f))
        val b = gate.accept(s(4, 10f, 0.05f))
        val c = gate.accept(s(8, 20f, 0.04f))
        assertEquals(listOf(0f), a.map { it.x })
        assertTrue("보류 중에는 그리지 않는다", b.isEmpty() && c.isEmpty())
        val d = gate.accept(s(12, 30f, 0.2f))
        assertEquals(listOf(10f, 20f, 30f), d.map { it.x })
        val verdict = gate.finish(s(16, 40f, 0.2f))
        assertEquals(listOf(0f, 10f, 20f, 30f, 40f), (verdict as PenStrokeVerdict.Save).points.map { it.x })
        assertEquals(2, gate.stats().revivedPendingSamples)
        assertEquals(0, gate.stats().droppedTailSamples)
        assertEquals(0, gate.stats().strokesCut)
    }

    @Test
    fun 들었다_다시_누르면_두_획으로_끊는다() {
        // 12-17 운영: 펜을 살짝 들어도 UP 없이 약한 MOVE 가 이어져, 든 채 지나간 길까지 선이 됐다.
        val gate = PenGate()
        assertEquals(listOf(0f), gate.accept(s(0, 0f, 0.3f)).map { it.x })
        assertEquals(listOf(10f), gate.accept(s(4, 10f, 0.4f)).map { it.x })
        assertTrue(gate.accept(s(8, 60f, 0.05f)).isEmpty())
        assertTrue(gate.accept(s(12, 120f, 0.03f)).isEmpty())
        assertEquals(null, gate.lastCut)
        // 다시 누름: 앞 획은 마지막으로 그린 점(10)에서 끝나고, 새 획이 0.2 확정 규칙을 처음부터 탄다
        assertTrue(gate.accept(s(16, 200f, 0.12f)).isEmpty())
        val cut = checkNotNull(gate.lastCut)
        assertEquals(listOf(0f, 10f), cut.points.map { it.x })
        assertEquals(listOf(200f, 210f), gate.accept(s(20, 210f, 0.3f)).map { it.x })
        assertEquals(null, gate.lastCut)
        val second = gate.finish() as PenStrokeVerdict.Save
        assertEquals(listOf(200f, 210f), second.points.map { it.x })
        val st = gate.stats()
        assertEquals(1, st.strokesCut)
        assertEquals(2, st.strokesSaved)
        assertEquals(2, st.strokesSeen)
        assertEquals(0, st.revivedPendingSamples)
        // 보류 두 개는 앞 획의 끝 꼬리로 버렸다(10 → 60 → 120 = 110px)
        assertEquals(2, st.droppedTailSamples)
        assertEquals(110f, st.droppedTailLengthPx, 0.001f)
    }

    @Test
    fun 끊고_다시_누른_새_획이_확정을_못_넘으면_새_획만_버린다() {
        val gate = PenGate()
        gate.accept(s(0, 0f, 0.3f))
        gate.accept(s(4, 10f, 0.05f))
        gate.accept(s(8, 20f, 0.1133f))
        assertEquals(listOf(0f), checkNotNull(gate.lastCut).points.map { it.x })
        gate.accept(s(12, 30f, 0.05f))
        assertEquals(PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.NEVER_ALIVE), gate.finish())
        assertEquals(1, gate.stats().strokesSaved)
    }

    @Test
    fun 되살리기_거리를_넘으면_끊는다() {
        val gate = PenGate(PenGateConfig(reviveMaxPx = 25f))
        gate.accept(s(0, 0f, 0.3f))
        gate.accept(s(4, 10f, 0.05f))
        gate.accept(s(8, 20f, 0.05f))
        gate.accept(s(12, 30f, 0.3f)) // 보류 경로 30px > 25
        assertEquals(listOf(0f), checkNotNull(gate.lastCut).points.map { it.x })
        assertEquals(1, gate.stats().strokesCut)
    }

    @Test
    fun UP_표본이_끊으면_앞_획은_lastCut_에_남는다() {
        val gate = PenGate()
        gate.accept(s(0, 0f, 0.3f))
        gate.accept(s(4, 10f, 0.05f))
        val v = gate.finish(s(8, 20f, 0.3f))
        assertEquals(listOf(0f), checkNotNull(gate.lastCut).points.map { it.x })
        assertEquals(listOf(20f), (v as PenStrokeVerdict.Save).points.map { it.x })
    }

    @Test
    fun 웹이_보낸_gate_값을_쓴다() {
        val c = PenGateConfig.fromWeb(0.1, 0.08, 0.25, 60.0)
        assertEquals(PenGateConfig(onThreshold = 0.1f, offThreshold = 0.08f, confirmThreshold = 0.25f, reviveMaxPx = 60f), c)
        // 빠진 칸(NaN)은 그 칸만 기본값
        assertEquals(PenGateConfig(reviveMaxPx = 30f), PenGateConfig.fromWeb(Double.NaN, Double.NaN, Double.NaN, 30.0))
    }

    @Test
    fun gate_값이_이상하면_통째로_기본값() {
        val d = PenGateConfig()
        assertEquals(d, PenGateConfig.fromWeb(-1.0, 0.09, 0.2, 0.0)) // 0 이하 문턱
        assertEquals(d, PenGateConfig.fromWeb(0.05, 0.09, 0.2, 0.0)) // 끄는 문턱이 켜는 문턱보다 높음
        assertEquals(d, PenGateConfig.fromWeb(0.09, 0.09, 0.05, 0.0)) // 확정이 켜기보다 낮음
        assertEquals(d, PenGateConfig.fromWeb(0.09, 0.09, 1.5, 0.0)) // 필압은 1 을 넘지 않는다
        assertEquals(d, PenGateConfig.fromWeb(0.09, 0.09, 0.2, -5.0)) // 음수 거리
        assertEquals(d, PenGateConfig.fromWeb(0.09, 0.09, 0.2, 10_000.0)) // 윗한도 넘음
        assertEquals(d, PenGateConfig.fromWeb(Double.POSITIVE_INFINITY, 0.09, 0.2, 0.0)) // 숫자가 아님
    }

    @Test
    fun 끝_꼬리는_버리고_저장은_마지막_OFF_이상_점에서_끝난다() {
        val gate = PenGate()
        val (live, verdict) = run(
            gate,
            s(0, 0f, 0.3f), s(4, 10f, 0.25f), s(8, 20f, 0.08f), s(12, 30f, 0.05f), s(16, 40f, 0.03f),
        )
        assertEquals(listOf(0f, 10f), live.map { it.x })
        val points = (verdict as PenStrokeVerdict.Save).points
        assertEquals(listOf(0f, 10f), points.map { it.x })
        assertTrue(points.last().pressure >= 0.09f)
        val st = gate.stats()
        assertEquals(3, st.droppedTailSamples)
        // 마지막으로 그린 점(10)에서 보류 끝(40)까지 30px
        assertEquals(30f, st.droppedTailLengthPx, 0.001f)
        assertEquals(3, st.maxTailSamples)
    }

    @Test
    fun 문턱_경계값은_그린다() {
        val gate = PenGate()
        // 켜는 문턱 0.09 에서 모으기 시작하고, 확정 문턱 0.2 와 같으면 확정한다
        val (live, _) = run(gate, s(0, 0f, 0.09f), s(4, 1f, 0.2f))
        assertEquals(2, live.size)
    }

    @Test
    fun 최대_필압이_0_1133_뿐인_획은_뜬_펜과_같아_버린다() {
        // 12-15 이전엔 살렸다. 운영 0.3.4 에서 뜬 펜이 바로 이 모양(최대 0.113)으로 가짜 선을 냈다.
        val gate = PenGate()
        val (live, verdict) = run(gate, s(0, 0f, 0.0728f), s(4, 1f, 0.0935f), s(8, 2f, 0.1133f), s(12, 3f, 0.0935f))
        assertTrue(live.isEmpty())
        assertEquals(PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.NEVER_ALIVE), verdict)
    }

    @Test
    fun 획이_끝나면_다음_획은_새로_시작한다() {
        val gate = PenGate()
        run(gate, s(0, 0f, 0.3f), s(4, 1f, 0.02f))
        assertFalse(gate.isActive)
        val (live, verdict) = run(gate, s(100, 5f, 0.02f), s(104, 6f, 0.03f))
        assertTrue(live.isEmpty())
        assertTrue(verdict is PenStrokeVerdict.Discard)
        assertEquals(2, gate.stats().strokesSeen)
        assertEquals(1, gate.stats().strokesSaved)
    }

    @Test
    fun 취소하면_통째로_버린다() {
        val gate = PenGate()
        gate.accept(s(0, 0f, 0.3f))
        val v = gate.cancel()
        assertEquals(PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.CANCELED), v)
        assertEquals(1, gate.stats().strokesCanceled)
        assertFalse(gate.isActive)
    }

    @Test
    fun 선행_되돌려_그리기_거리를_주면_살아난_점_앞_약한_점도_그린다() {
        val gate = PenGate(PenGateConfig(leadBackfillPx = 15f))
        val (live, _) = run(gate, s(0, 0f, 0.03f), s(4, 10f, 0.05f), s(8, 20f, 0.06f), s(12, 30f, 0.3f))
        // 30→20 은 10px, 20→10 은 합계 20px 로 15 를 넘으므로 x=20 만 따라 그린다
        assertEquals(listOf(20f, 30f), live.map { it.x })
    }

    @Test(expected = IllegalArgumentException::class)
    fun 손가락_표본은_받지_않는다() {
        PenGate().accept(s(0, 0f, 0.5f, PenTool.FINGER))
    }

    @Test
    fun 지우개도_같은_규칙으로_받는다() {
        val gate = PenGate()
        val out = gate.accept(s(0, 0f, 0.5f, PenTool.ERASER))
        assertEquals(1, out.size)
    }

    @Test(expected = IllegalArgumentException::class)
    fun 켜는_문턱보다_끄는_문턱이_높으면_거절한다() {
        PenGateConfig(onThreshold = 0.05f, offThreshold = 0.09f)
    }


    @Test
    fun 뜬_펜이_확정_문턱을_못_넘으면_안_그리고_버린다() {
        // 12-15 운영: 뜬 펜이 0.0935 · 0.1133 을 가끔 넘으며 수백 표본 이어짐
        val gate = PenGate()
        val samples = (0 until 60).map { i -> s(i * 4L, i.toFloat(), if (i % 7 == 3) 0.1133f else 0.0508f) }
        val (live, verdict) = run(gate, *samples.toTypedArray())
        assertTrue(live.isEmpty())
        assertEquals(PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.NEVER_ALIVE), verdict)
    }

    @Test
    fun 확정_문턱을_넘는_순간_모아둔_점을_한꺼번에_그린다() {
        val gate = PenGate()
        assertTrue(gate.accept(s(0, 0f, 0.05f)).isEmpty())
        assertTrue(gate.accept(s(4, 1f, 0.12f)).isEmpty())
        assertTrue(gate.accept(s(8, 2f, 0.07f)).isEmpty())
        val out = gate.accept(s(12, 3f, 0.25f))
        assertEquals(listOf(1f, 2f, 3f), out.map { it.x })
        assertEquals(listOf(4f), gate.accept(s(16, 4f, 0.3f)).map { it.x })
        assertTrue(gate.finish() is PenStrokeVerdict.Save)
    }
}
