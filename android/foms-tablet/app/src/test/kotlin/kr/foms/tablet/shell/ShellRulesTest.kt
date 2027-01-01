package kr.foms.tablet.shell

import kr.foms.tablet.diag.DiagRules
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ShellRulesTest {
    private val page = "https://erp.test/erp/production/home"

    @Test fun takesEveryPickedPhoto() {
        assertEquals(listOf("a", "b", "c"), pickedFiles(listOf("a", "b", "c"), null))
        assertEquals(listOf("a", "b"), pickedFiles(listOf("a", null, "b"), "a"))
        assertEquals(listOf("a"), pickedFiles(emptyList(), "a"))
        assertEquals(emptyList<String>(), pickedFiles(emptyList<String>(), null))
    }

    @Test fun errorStaysWhenItsOwnPageStartsAfterwards() {
        val e = NavError()
        e.failed(page)
        assertFalse(e.started("$page#top"))
        e.finished(page)
        assertTrue(e.showing)
    }

    @Test fun errorStaysWhenThePageStartedFirst() {
        val e = NavError()
        assertTrue(e.started(page))
        e.failed(page)
        e.finished(page)
        assertTrue(e.showing)
        assertTrue(e.started(page)) // 새로 읽기는 안내를 걷는다
        assertFalse(e.showing)
    }

    @Test fun errorGoesWhenAnotherPageOpensOrRetried() {
        val e = NavError()
        e.failed(page)
        assertTrue(e.started("https://erp.test/login"))
        e.failed(page)
        assertEquals(page, e.clear())
        assertNull(e.clear())
        assertTrue(e.started(page))
        assertFalse(e.showing)
    }

    @Test fun hiddenMenuNeedsALongStillPress() {
        val c = CornerHold(72f, 96f, 16f)
        repeat(5) {
            assertTrue(c.down(10f, 10f, finger = true, now = it * 200L))
            assertFalse(c.take(it * 200L + 100))
            c.cancel()
        }
        assertTrue(c.down(10f, 10f, finger = true, now = 10_000))
        assertFalse(c.take(14_999))
        assertTrue(c.take(15_000))
        assertFalse(c.take(16_000))
    }

    @Test fun hiddenMenuIgnoresPenSlidingAndOtherPlaces() {
        val c = CornerHold(72f, 96f, 16f)
        assertFalse(c.down(10f, 10f, finger = false, now = 0))
        assertFalse(c.down(73f, 10f, finger = true, now = 0))
        assertFalse(c.down(10f, 97f, finger = true, now = 0))
        c.down(10f, 10f, finger = true, now = 0)
        c.move(20f, 10f)
        assertTrue(c.holding)
        c.move(27f, 10f)
        assertFalse(c.take(6000))
    }

    @Test fun frozenPageIsReopenedOnlyAfterTheLimit() {
        val h = PageHang(25_000)
        assertFalse(h.silent(0, inFront = true))
        assertFalse(h.silent(20_000, inFront = true))
        assertTrue(h.silent(25_000, inFront = true))
        assertFalse(h.silent(30_000, inFront = true))
        h.answered()
        assertFalse(h.silent(60_000, inFront = true))
        assertFalse(h.silent(90_000, inFront = false)) // 묻는 창이 떠 있다
        assertFalse(h.silent(95_000, inFront = true))
    }

    @Test fun deathNotesPassTheServerRules() {
        assertTrue(DiagRules.valid(mapOf("ev" to "page_hang")))
        assertTrue(DiagRules.valid(mapOf("ev" to "page_gone", "crash" to 1)))
    }

    @Test fun onlyStoredPicturesOpenInside() {
        val host = "abc.r2.cloudflarestorage.com"
        assertTrue(isStoredPicture("https", host, -1, "/b/orders/1/a.PNG"))
        assertFalse(isStoredPicture("https", host, -1, "/b/orders/1/a.pdf"))
        assertFalse(isStoredPicture("http", host, -1, "/a.png"))
        assertFalse(isStoredPicture("https", "r2.cloudflarestorage.com.evil.test", -1, "/a.png"))
        assertFalse(isStoredPicture("https", null, -1, "/a.png"))
    }
}
