package kr.foms.tablet.pen

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class WetCloseTest {
    private fun pt(x: Float, y: Float, t: Long) = WetClose.Pt(x, y, t)

    @Test
    fun 앞_점과_자리가_다르면_끝_점을_그대로_쓴다() {
        assertEquals(pt(10f, 11f, 20), WetClose.closing(pt(10f, 11f, 20), pt(9f, 11f, 16)))
    }

    @Test
    fun 한자리에_멈췄다_떼면_앞_점에서_살짝_밀어_잉크가_받게_한다() {
        val prev = pt(10f, 11f, 16)
        val c = WetClose.closing(pt(10f, 11f, 40), prev)
        assertNotEquals(prev.x to prev.y, c.x to c.y)
        assertTrue(c.tMs > prev.tMs)
        assertTrue(kotlin.math.abs(c.x - prev.x) <= 0.011f && c.y == prev.y)
    }

    @Test
    fun 콕_찍은_점은_시작과_같은_자리라도_닫힌다() {
        val start = pt(5f, 5f, 0)
        val c = WetClose.closing(start, start)
        assertTrue(c.tMs == 1L && c.x != start.x)
    }

    @Test
    fun 앞_점이_없으면_그대로() {
        assertEquals(pt(1f, 2f, 3), WetClose.closing(pt(1f, 2f, 3), null))
    }
}
