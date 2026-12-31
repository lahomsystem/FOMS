package kr.foms.tablet.ink

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PenInsideTest {
    private val rect = CssRect(0f, -200f, 800f, 1200f) // 확대해서 위로 삐져나온 svg
    private val clip = CssRect(0f, 100f, 800f, 700f) // 눈에 보이는 그림 칸

    @Test
    fun 보이는_칸_위_메뉴_자리는_펜을_받지_않는다() {
        assertFalse(penInside(rect, clip, 50f, 40f))
    }

    @Test
    fun 보이는_칸_안은_받는다() {
        assertTrue(penInside(rect, clip, 50f, 300f))
    }

    @Test
    fun 옛_웹처럼_clip_이_없으면_rect_만_본다() {
        assertTrue(penInside(rect, null, 50f, 40f))
        assertFalse(penInside(null, null, 50f, 40f))
    }

    @Test
    fun 손바닥이_남아_있어도_그림_밖_단추_누름은_웹으로_넘긴다() {
        assertTrue(passToWeb(penHeld = false, onDrawing = false, palm = false))
    }

    @Test
    fun 쓰는_중이거나_그림_안이거나_손바닥이면_넘기지_않는다() {
        assertFalse(passToWeb(penHeld = true, onDrawing = false, palm = false))
        assertFalse(passToWeb(penHeld = false, onDrawing = true, palm = false))
        assertFalse(passToWeb(penHeld = false, onDrawing = false, palm = true))
    }
}
