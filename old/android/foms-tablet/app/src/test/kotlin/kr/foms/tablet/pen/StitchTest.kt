package kr.foms.tablet.pen

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class StitchTest {
    private fun s(t: Long, x: Float, y: Float, p: Float = 0.3f) = PenSample(t, x, y, p, PenTool.STYLUS)

    /** 앱(InkOverlay)과 같은 차례로 조각 하나를 돌린다. 돌려주는 값: 이어졌는가(저장 안 되면 null). */
    private class Sim(val cfgMs: Long = Stitch.STITCH_MS) {
        val gate = PenGate()
        val st = Stitcher()
        var sent = 0
        var joins = 0
        var saved = 0

        fun piece(samples: List<PenSample>): Boolean? {
            val down = samples.first()
            if (st.due(down.tMs, segmentOpen = false)) sent++
            if (st.onDown(down.tMs, down.x, down.y)) sent++
            var alive = false
            var last: PenSample? = null
            for (p in samples) {
                val out = gate.accept(p)
                if (out.isNotEmpty()) {
                    if (!alive) {
                        alive = true
                        st.onAlive()
                    }
                    last = out.last()
                }
            }
            val v = gate.finish()
            return if (v is PenStrokeVerdict.Save) {
                val end = checkNotNull(last)
                val j = st.onSaved(end.x, end.y, samples.last().tMs)
                saved++
                if (j) joins++
                j
            } else {
                st.onDropped()
                null
            }
        }

        fun end() {
            if (st.flush()) sent++
        }
    }

    @Test
    fun 가까이_곧바로_다시_닿으면_잇는다() {
        val sim = Sim()
        assertEquals(false, sim.piece(listOf(s(0, 0f, 0f), s(10, 50f, 0f), s(20, 100f, 0f))))
        // UP(20ms) 뒤 100ms, 끝(100,0)에서 10px
        assertEquals(true, sim.piece(listOf(s(120, 106f, 8f), s(130, 140f, 8f), s(140, 180f, 8f))))
        sim.end()
        assertEquals(1, sim.joins)
        assertEquals(1, sim.sent)
    }

    @Test
    fun 멀거나_늦으면_따로_보낸다() {
        val far = Sim()
        far.piece(listOf(s(0, 0f, 0f), s(20, 100f, 0f)))
        assertEquals(false, far.piece(listOf(s(100, 130f, 0f), s(120, 160f, 0f)))) // 30px
        far.end()
        assertEquals(0, far.joins)
        assertEquals(2, far.sent)

        val late = Sim()
        late.piece(listOf(s(0, 0f, 0f), s(20, 100f, 0f)))
        assertEquals(false, late.piece(listOf(s(201, 100f, 0f), s(220, 150f, 0f)))) // 181ms
        late.end()
        assertEquals(0, late.joins)
        assertEquals(2, late.sent)
    }

    @Test
    fun 헛선_조각은_잇지_않고_앞_획은_기다림_뒤에_나간다() {
        val sim = Sim()
        sim.piece(listOf(s(0, 0f, 0f), s(20, 100f, 0f)))
        // 가까이 · 곧바로 닿았지만 필압이 약해 살아나지 못함
        assertEquals(null, sim.piece(listOf(s(60, 101f, 0f, 0.05f), s(300, 102f, 0f, 0.05f))))
        assertEquals(0, sim.joins)
        // 후보 조각이 열려 있는 동안은 기다림이 끝나도 안 보낸다
        val st = Stitcher()
        st.onSaved(0f, 0f, 0)
        assertFalse(st.onDown(100, 5f, 0f))
        assertFalse(st.due(500, segmentOpen = true))
        st.onDropped()
        assertTrue(st.due(500, segmentOpen = false))
        // 조각이 끝난 뒤 기다림이 지났으면 다음 DOWN 앞에서 보낸다
        assertTrue(sim.st.due(1000, segmentOpen = false))
    }

    @Test
    fun 획_잇기는_꺼져_있다() {
        // 12-14 운영 태블릿: 작게 쓴 32획 중 12획이 앞 획에 붙어 쓰지 않은 선이 생겼다(사장님 "끄고 운영에 올리기").
        // 다시 켜려면 사장님 확인과 기기 숫자가 먼저다.
        assertFalse(Stitch.ENABLED)
    }

    @Test
    fun 경계값() {
        assertTrue(Stitch.canJoin(0, 0f, 0f, 180, 24f, 0f))
        assertFalse(Stitch.canJoin(0, 0f, 0f, 181, 0f, 0f))
        assertFalse(Stitch.canJoin(0, 0f, 0f, 10, 24.1f, 0f))
        assertFalse(Stitch.canJoin(100, 0f, 0f, 50, 0f, 0f)) // 시간이 거꾸로
    }

    @Test
    fun 진단_기록의_손날_대고_쓰기_단계에서_잇는_횟수() {
        val stream = checkNotNull(javaClass.classLoader!!.getResourceAsStream("pen/max_20261210.csv"))
        val lines = stream.bufferedReader(Charsets.UTF_8).readLines().drop(1).filter { it.isNotBlank() }
        val pieces = ArrayList<List<PenSample>>()
        var cur: MutableList<PenSample>? = null
        for (line in lines) {
            val c = line.split(',')
            if (c[0] != PHASE || c[4] != "STYLUS") continue
            val p = PenSample(c[1].toLong(), c[5].toFloat(), c[6].toFloat(), c[7].toFloat(), PenTool.STYLUS)
            when (c[2]) {
                "DOWN" -> cur = mutableListOf(p)
                "UP" -> { checkNotNull(cur) += p; pieces += cur!!; cur = null }
                else -> checkNotNull(cur) += p
            }
        }
        assertTrue("손날 대고 쓰기 단계 획이 없음", pieces.isNotEmpty())
        val sim = Sim()
        for (piece in pieces) sim.piece(piece)
        sim.end()
        println(
            "\n[잇기 · $PHASE] 조각 ${pieces.size} | 저장 ${sim.saved} | 이어 붙음 ${sim.joins} | 보낸 획 ${sim.sent}" +
                " (STITCH_MS=${Stitch.STITCH_MS}, STITCH_PX=${Stitch.STITCH_PX})",
        )
        // 저장한 조각은 이어 붙거나 따로 나가거나 둘 중 하나다
        assertEquals(sim.saved, sim.joins + sim.sent)
    }

    private companion object {
        const val PHASE = "손날 대고 쓰기"
    }
}
