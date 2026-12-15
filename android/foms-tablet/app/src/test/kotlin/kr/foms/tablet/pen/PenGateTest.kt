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
    fun 보류했다가_되살아나면_보류까지_그린다() {
        val gate = PenGate()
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
