package kr.foms.tablet.update

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UpdateClockTest {
    private val minute = 60_000L

    @Test fun checksOnResumeEveryHalfHour() {
        assertTrue(UpdateClock.dueOnResume(0, 5))
        assertFalse(UpdateClock.dueOnResume(minute, 30 * minute))
        assertTrue(UpdateClock.dueOnResume(minute, 31 * minute))
    }

    @Test fun keepsCheckingWhileTheTabletStaysOn() {
        assertEquals(180 * minute, UpdateClock.nextWait(minute, minute, waiting = false))
        assertEquals(60 * minute, UpdateClock.nextWait(minute, 121 * minute, waiting = false))
        assertFalse(UpdateClock.dueWhileOpen(minute, 180 * minute))
        assertTrue(UpdateClock.dueWhileOpen(minute, 181 * minute))
        assertEquals(1000L, UpdateClock.nextWait(minute, 900 * minute, waiting = false))
        assertEquals(5 * minute, UpdateClock.nextWait(minute, 2 * minute, waiting = true))
    }

    @Test fun installsWhileOpenOnlyAtNightWhenNobodyTouches() {
        assertTrue(UpdateClock.quietNight(0, 30 * minute))
        assertTrue(UpdateClock.quietNight(4, 90 * minute))
        assertFalse(UpdateClock.quietNight(3, 29 * minute))
        assertFalse(UpdateClock.quietNight(5, 300 * minute))
        assertFalse(UpdateClock.quietNight(13, 300 * minute))
        assertFalse(UpdateClock.quietNight(23, 300 * minute))
    }
}
