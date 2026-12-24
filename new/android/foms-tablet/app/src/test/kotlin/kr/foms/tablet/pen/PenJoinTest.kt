package kr.foms.tablet.pen

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 이어 붙이기(0.4.0). InkOverlay 가 조각마다 부르는 차례를 그대로 흉내 낸다:
 * DOWN 에 canJoin → (이으면) continueLine → 표본 → finish → 저장이면 saved(마지막 그린 점) · up.
 * 12-19 올도큐브 t1201: 펜을 누른 채 기기가 UP 을 보내고, 다시 닿은 조각은 최대 필압이 0.075~0.195 뿐이었다.
 */
class PenJoinTest {
    private val pen = "pen"

    private fun s(t: Long, x: Float, p: Float) = PenSample(t, x, 0f, p, PenTool.STYLUS)

    private class Piece(val joined: Boolean, val live: List<PenSample>, val verdict: PenStrokeVerdict)

    /** 조각 하나를 흘려 넣는다. 마지막 표본이 UP. */
    private fun piece(gate: PenGate, join: PenJoin, vararg samples: PenSample, tool: Any = pen): Piece {
        val down = samples.first()
        val joined = join.canJoin(down.tMs, down.x, down.y, tool, gate.config.stitchMs, gate.config.stitchPx)
        if (joined) gate.continueLine()
        val live = ArrayList<PenSample>()
        for (x in samples) live += gate.accept(x)
        val verdict = gate.finish()
        join.up(samples.last().tMs)
        if (verdict is PenStrokeVerdict.Save) {
            val end = verdict.points.last()
            join.saved(end.x, end.y, tool)
        } else {
            join.notSaved()
        }
        return Piece(joined, live, verdict)
    }

    /** 제대로 쓴 첫 조각: 0~40ms, x 0→10, 마지막 그린 점 x=10(UP 표본은 0.25 라 그린다). */
    private fun firstPiece(gate: PenGate, join: PenJoin): Piece =
        piece(gate, join, s(0, 0f, 0.3f), s(10, 3f, 0.5f), s(20, 6f, 0.5f), s(30, 8f, 0.3f), s(40, 10f, 0.25f))

    /** 기기가 끊은 뒤 다시 닿은 약한 조각: 최대 필압 0.1(확정 0.2 를 못 넘는다). */
    private fun weakPiece(gate: PenGate, join: PenJoin, t0: Long, x0: Float): Piece =
        piece(gate, join, s(t0, x0, 0.0f), s(t0 + 8, x0 + 2f, 0.1f), s(t0 + 16, x0 + 4f, 0.1f), s(t0 + 24, x0 + 6f, 0.1f))

    @Test
    fun 기본값은_이어_붙이기_꺼짐_약한_둘째_조각은_버린다() {
        val gate = PenGate()
        val join = PenJoin()
        assertEquals(0L, gate.config.stitchMs)
        assertEquals(0f, gate.config.stitchPx, 0f)
        val a = firstPiece(gate, join)
        assertTrue(a.verdict is PenStrokeVerdict.Save)
        val b = weakPiece(gate, join, t0 = 60, x0 = 11f)
        assertFalse(b.joined)
        assertTrue(b.live.isEmpty())
        assertEquals(PenStrokeVerdict.Discard(PenStrokeVerdict.Reason.NEVER_ALIVE), b.verdict)
        assertEquals(1, gate.stats().strokesSaved)
    }

    @Test
    fun 켜면_시간과_거리_안의_약한_조각이_앞_선에_이어_그려진다() {
        val gate = PenGate(PenGateConfig(stitchMs = 150L, stitchPx = 40f))
        val join = PenJoin()
        firstPiece(gate, join)
        assertEquals(10f to 0f, join.end)
        val b = weakPiece(gate, join, t0 = 60, x0 = 11f)
        assertTrue(b.joined)
        // 필압 0 인 첫 표본은 버리고 0.1 표본 셋은 그린다
        assertEquals(listOf(13f, 15f, 17f), b.live.map { it.x })
        val v = b.verdict as PenStrokeVerdict.Save
        assertEquals(3, v.points.size)
        assertEquals(17f to 0f, join.end)
        // 이어 붙인 조각이 저장됐으니 그다음 조각도 이을 수 있다
        assertTrue(weakPiece(gate, join, t0 = 120, x0 = 18f).joined)
    }

    @Test
    fun 시간이나_거리를_넘으면_잇지_않는다() {
        val cfg = PenGateConfig(stitchMs = 150L, stitchPx = 40f)
        // 시간 넘음: UP 40ms 뒤 151ms 를 넘겨 내림
        PenGate(cfg).let { g ->
            val j = PenJoin()
            firstPiece(g, j)
            val b = weakPiece(g, j, t0 = 40 + 151, x0 = 11f)
            assertFalse(b.joined)
            assertTrue(b.verdict is PenStrokeVerdict.Discard)
        }
        // 거리 넘음: 끝 점 x=10 에서 41px
        PenGate(cfg).let { g ->
            val j = PenJoin()
            firstPiece(g, j)
            val b = weakPiece(g, j, t0 = 60, x0 = 51f)
            assertFalse(b.joined)
            assertTrue(b.verdict is PenStrokeVerdict.Discard)
        }
        // 경계: 정확히 150ms · 40px 는 잇는다
        PenGate(cfg).let { g ->
            val j = PenJoin()
            firstPiece(g, j)
            assertTrue(weakPiece(g, j, t0 = 40 + 150, x0 = 50f).joined)
        }
    }

    @Test
    fun 앞_조각이_버려졌거나_도구가_다르면_잇지_않는다() {
        val gate = PenGate(PenGateConfig(stitchMs = 150L, stitchPx = 40f))
        val join = PenJoin()
        firstPiece(gate, join)
        // 다른 도구(색 · 굵기가 다른 펜)
        assertFalse(weakPiece(gate, PenJoin().also { it.saved(10f, 0f, "marker"); it.up(40) }, 60, 11f).joined)
        // 앞 조각이 뜬 펜이라 버려짐 → 그다음 조각은 처음부터 확정을 거친다
        val ghost = piece(gate, join, s(60, 11f, 0.05f), s(70, 12f, 0.06f))
        assertTrue(ghost.verdict is PenStrokeVerdict.Discard)
        assertFalse(weakPiece(gate, join, t0 = 80, x0 = 12f).joined)
    }

    @Test
    fun 켜도_새로_그은_획은_최대_0_11_이면_뜬_펜이라_버린다() {
        val gate = PenGate(PenGateConfig(stitchMs = 400L, stitchPx = 80f))
        val join = PenJoin()
        // 앞 획이 없다
        val ghost = piece(gate, join, s(0, 0f, 0.05f), s(10, 5f, 0.094f), s(20, 10f, 0.11f), s(30, 15f, 0.08f))
        assertFalse(ghost.joined)
        assertTrue(ghost.live.isEmpty())
        assertTrue(ghost.verdict is PenStrokeVerdict.Discard)
        // 앞 획이 있어도 멀리서 새로 시작하면 마찬가지
        firstPiece(gate, join)
        val far = piece(gate, join, s(100, 200f, 0.094f), s(110, 205f, 0.11f), s(120, 210f, 0.08f))
        assertFalse(far.joined)
        assertTrue(far.verdict is PenStrokeVerdict.Discard)
    }

    @Test
    fun 이어_붙인_조각도_살아난_뒤에는_끝_꼬리를_버린다() {
        val gate = PenGate(PenGateConfig(stitchMs = 150L, stitchPx = 40f))
        val join = PenJoin()
        firstPiece(gate, join)
        val b = piece(gate, join, s(60, 11f, 0.1f), s(68, 13f, 0.12f), s(76, 14f, 0.03f), s(84, 15f, 0.0f))
        assertTrue(b.joined)
        assertEquals(listOf(11f, 13f), (b.verdict as PenStrokeVerdict.Save).points.map { it.x })
    }

    @Test
    fun 웹이_보낸_이어_붙이기_값을_읽고_이상하면_기본값() {
        val c = PenGateConfig.fromWeb(0.09, 0.09, 0.2, 0.0, 120.0, 30.0)
        assertEquals(120L, c.stitchMs)
        assertEquals(30f, c.stitchPx, 0f)
        // 옛 웹(칸 없음)은 꺼짐
        val old = PenGateConfig.fromWeb(0.09, 0.09, 0.2, 0.0)
        assertEquals(0L, old.stitchMs)
        assertEquals(0f, old.stitchPx, 0f)
        // 한 칸만 빠지면 그 칸만 기본값
        assertEquals(PenGateConfig(stitchMs = 200L), PenGateConfig.fromWeb(Double.NaN, Double.NaN, Double.NaN, Double.NaN, 200.0, Double.NaN))
        // 윗한도 경계는 받는다
        assertEquals(PenGateConfig(stitchMs = 400L, stitchPx = 80f), PenGateConfig.fromWeb(0.09, 0.09, 0.2, 0.0, 400.0, 80.0))
        val d = PenGateConfig()
        assertEquals(d, PenGateConfig.fromWeb(0.1, 0.08, 0.25, 60.0, 401.0, 30.0)) // 시간 윗한도 넘음
        assertEquals(d, PenGateConfig.fromWeb(0.1, 0.08, 0.25, 60.0, 120.0, 81.0)) // 거리 윗한도 넘음
        assertEquals(d, PenGateConfig.fromWeb(0.1, 0.08, 0.25, 60.0, -1.0, 30.0)) // 음수
        assertEquals(d, PenGateConfig.fromWeb(0.1, 0.08, 0.25, 60.0, 120.0, -0.5))
        assertEquals(d, PenGateConfig.fromWeb(0.1, 0.08, 0.25, 60.0, Double.POSITIVE_INFINITY, 30.0)) // 숫자가 아님
        assertEquals(d, PenGateConfig.fromWeb(0.1, 0.08, 0.25, 60.0, 1e12, 30.0))
    }

    @Test
    fun 앞_UP_뒤_ms_와_앞_획_끝에서_뛴_거리를_잰다() {
        val join = PenJoin()
        assertEquals(-1L, join.upGapMs(100))
        assertEquals(-1f, join.jumpPx(3f, 4f), 0f)
        join.saved(0f, 0f, pen)
        join.up(40)
        assertEquals(60L, join.upGapMs(100))
        assertEquals(5f, join.jumpPx(3f, 4f), 1e-6f)
        // 버려진 조각 뒤에도 앞 획 끝은 그대로 재지만 잇지는 않는다
        join.notSaved()
        assertEquals(5f, join.jumpPx(3f, 4f), 1e-6f)
        assertFalse(join.canJoin(100, 3f, 4f, pen, 150, 40f))
        join.clear()
        assertEquals(-1L, join.upGapMs(100))
        assertEquals(-1f, join.jumpPx(3f, 4f), 0f)
    }
}
