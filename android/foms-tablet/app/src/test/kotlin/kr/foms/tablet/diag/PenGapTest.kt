package kr.foms.tablet.diag

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PenGapTest {
    @Test
    fun `앞 UP 이 없으면 빈 기록`() {
        PenGap.down(0L) // 앞 시험이 남긴 상태를 비운다
        PenGap.hover(10L, PenGap.MOVE)
        assertTrue(PenGap.down(20L).isEmpty())
    }

    @Test
    fun `UP 뒤 HOVER 를 세고 처음 · 마지막 때를 적는다`() {
        PenGap.up(1000L)
        PenGap.hover(1012L, PenGap.ENTER)
        PenGap.hover(1020L, PenGap.MOVE)
        PenGap.hover(1100L, PenGap.EXIT)
        PenGap.hover(1200L, PenGap.ENTER)
        val m = PenGap.down(1282L)
        assertEquals(4, m["hv"])
        assertEquals(1, m["hvx"])
        assertEquals(12L, m["hvf"])
        assertEquals(82L, m["hvl"])
    }

    @Test
    fun `HOVER 가 없으면 hv 0 만 적고 DOWN 뒤로는 세지 않는다`() {
        PenGap.up(500L)
        val m = PenGap.down(782L)
        assertEquals(mapOf<String, Any>("hv" to 0), m)
        assertNull(m["hvx"])
        PenGap.hover(800L, PenGap.MOVE)
        assertTrue(PenGap.down(900L).isEmpty())
    }

    @Test
    fun `새 UP 은 앞 사이 기록을 지운다`() {
        PenGap.up(0L)
        PenGap.hover(5L, PenGap.MOVE)
        PenGap.up(100L)
        assertEquals(mapOf<String, Any>("hv" to 0), PenGap.down(150L))
    }
}
