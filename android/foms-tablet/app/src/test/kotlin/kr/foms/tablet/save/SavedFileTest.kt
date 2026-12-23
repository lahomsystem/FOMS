package kr.foms.tablet.save

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class SavedFileTest {
    @Test fun readsPngDataUrl() {
        val f = SavedFile.of("시공일정_2026-12-23.png", "data:image/png;base64,iVBORw==")
        assertEquals("시공일정_2026-12-23.png", f.name)
        assertEquals("image/png", f.mime)
        assertArrayEquals(byteArrayOf(0x89.toByte(), 0x50, 0x4e, 0x47), f.bytes)
    }

    @Test fun keepsMimeWithoutParameters() {
        assertEquals("text/csv", SavedFile.of("a.csv", "data:text/csv;charset=utf-8;base64,YQ==").mime)
        assertEquals("application/octet-stream", SavedFile.of("a", "data:;base64,YQ==").mime)
    }

    @Test fun refusesEmptyOrBroken() {
        for (bad in listOf("", "data:image/png;base64,", "data:text/plain,a", "https://x/y,z", "data:image/png;base64,%%")) {
            assertThrows(IllegalArgumentException::class.java) { SavedFile.of("a.png", bad) }
        }
    }

    @Test fun nameCannotLeaveFolder() {
        assertEquals("_.._x_.png", SavedFile.safeName("../../x?.png"))
        assertEquals("FOMS", SavedFile.safeName(" "))
    }

    @Test
    fun suffixGoesBeforeExtension() {
        fun n(x: String) = SavedFile(x, "image/png", byteArrayOf(1)).withSuffix("101112").name
        assertEquals("시공일정_2026-12-24_101112.png", n("시공일정_2026-12-24.png"))
        assertEquals("FOMS_101112", n("FOMS"))
    }
}
