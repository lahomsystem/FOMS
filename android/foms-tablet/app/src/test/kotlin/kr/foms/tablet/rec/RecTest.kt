package kr.foms.tablet.rec

import java.io.ByteArrayInputStream
import java.util.Base64
import java.util.zip.GZIPInputStream
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** 펜 점 단위 녹화(0.4.2): 시간 · 가득 · 조각 합치기 · 줄 모양 · 꺼짐. 안드로이드 클래스는 쓰지 않는다. */
class RecTest {
    private class FakeClock(var up: Long = 5_000_000L, var epoch: Long = 1_766_000_000_000L) : RecClock {
        override fun uptimeMs(): Long = up
        override fun epochMs(): Long = epoch
    }

    private val meta = RecMeta(15, 1920, 1200, 2000)
    private val clock = FakeClock()
    private val lineRe = Regex("^[A-Z](,-?[0-9]{1,12}){0,40}$")

    @Before
    fun setUp() {
        Rec.resetForTest()
        Rec.clock = clock
        Rec.executor = { it.run() } // 조각 만들기를 같은 스레드에서
        Rec.sidGen = { "sid000000001" }
    }

    @After
    fun tearDown() {
        Rec.resetForTest()
    }

    /** 사건 하나(E 한 줄 + P 한 줄)를 적는다. */
    private fun feed(core: RecCore, n: Int) {
        val ok = core.beginEvent(0, clock.up, clock.up - 10, 2, 0, 1, 0, 0, 0x4002, 7, 0, 0)
        if (!ok) return
        core.putPointer(
            0, clock.up, 0, 2,
            java.lang.Float.floatToRawIntBits(100.5f + n), java.lang.Float.floatToRawIntBits(-20.25f),
            java.lang.Float.floatToRawIntBits(0.43f),
            120, 5300, 4100, 6000, 5000, -1571, 0, 300, RecFormat.RAW_NONE, RecFormat.RAW_NONE,
        )
    }

    private fun gunzip(b64: String): String =
        GZIPInputStream(ByteArrayInputStream(Base64.getDecoder().decode(b64))).bufferedReader(Charsets.US_ASCII).readText()

    @Test
    fun 시간이_다_되면_멈춘다_기본은_120초() {
        assertTrue(Rec.start(0, meta))
        assertTrue(Rec.on)
        clock.up += 119_999
        Rec.tick()
        assertTrue(Rec.on)
        clock.up += 1
        Rec.tick()
        assertFalse(Rec.on)
        val st = Rec.state()
        assertEquals("time", st.why)
        assertEquals(120_000L, st.ms)
        assertTrue(st.chunks >= 1)
    }

    @Test
    fun 한도는_300초로_막는다() {
        assertEquals(300, Rec.clampMaxS(9999))
        assertEquals(120, Rec.clampMaxS(0))
        assertEquals(30, Rec.clampMaxS(30))
        Rec.start(9999, meta)
        clock.up += 299_999
        Rec.tick()
        assertTrue(Rec.on)
        clock.up += 1
        Rec.tick()
        assertFalse(Rec.on)
        assertEquals("time", Rec.state().why)
    }

    @Test
    fun 사건이_와도_시간이_지났으면_적지_않고_멈춘다() {
        val core = RecCore(clock, 100)
        core.start(10, meta, "s")
        feed(core, 0)
        assertEquals(2, core.rows)
        clock.up += 10_000
        feed(core, 1)
        assertFalse(core.on)
        assertEquals("time", core.why)
        assertEquals(2, core.rows)
    }

    @Test
    fun 줄이_가득_차면_full_로_멈춘다() {
        Rec.capacityRows = 5
        Rec.start(120, meta)
        val core = RecCore(clock, 5)
        core.start(120, meta, "x")
        feed(core, 0) // 2
        feed(core, 1) // 4
        feed(core, 2) // 6 > 5 → 멈춤
        assertFalse(core.on)
        assertEquals("full", core.why)
        assertEquals(4, core.rows)

        Rec.mark(RecFormat.MK_STEP, 1, 0) // 1
        Rec.mark(RecFormat.MK_STEP, 2, 0) // 2
        Rec.mark(RecFormat.MK_STEP, 3, 0) // 3
        Rec.mark(RecFormat.MK_STEP, 4, 0) // 4
        Rec.mark(RecFormat.MK_STEP, 5, 0) // 5
        assertTrue(Rec.on)
        Rec.mark(RecFormat.MK_STEP, 6, 0) // 넘침
        assertFalse(Rec.on)
        val st = Rec.state()
        assertEquals("full", st.why)
        assertEquals(5, st.rows)
    }

    @Test
    fun 조각을_풀어_이으면_전체_글과_같다() {
        val core = RecCore(clock, 40_000)
        core.start(120, meta, "abc")
        for (i in 0 until 4000) {
            clock.up += 5
            feed(core, i)
            if (i % 100 == 0) core.mark(RecFormat.MK_SEG_START, 1, -1)
        }
        core.stop("user")
        val snap = core.snapshot()
        val full = RecFormat.formatAll(snap)

        val chunks = RecChunker.build("abc", snap)
        assertTrue(chunks.size > 2)
        assertEquals(snap.rows + 1, chunks.sumOf { it.rows })
        val joined = chunks.joinToString("") { gunzip(it.gz) }
        assertEquals(full, joined)
        chunks.forEachIndexed { i, c ->
            assertEquals(i, c.seq)
            assertEquals(chunks.size, c.total)
            assertFalse(c.gz.contains('\n'))
            assertEquals(c.rows, gunzip(c.gz).count { it == '\n' })
        }
        assertTrue(joined.startsWith("H,1,15,"))
    }

    @Test
    fun 조각은_2000줄씩이고_4만줄이어도_40조각_안이다() {
        assertEquals(2_000, RecFormat.LINES_PER_CHUNK)
        val core = RecCore(clock, 40_000)
        core.start(300, meta, "big")
        for (i in 0 until 20_000) {
            clock.up += 1
            feed(core, i)
        }
        core.stop("user")
        val snap = core.snapshot()
        assertEquals(40_000, snap.rows)
        val chunks = RecChunker.build("big", snap)
        assertEquals(21, chunks.size)
        assertTrue(chunks.size <= 40)
        assertTrue(chunks.all { it.rows <= 2_000 && it.sid == "big" })
    }

    @Test
    fun 조각을_만드는_중에는_새_녹화를_받지_않고_멈춘_녹화를_지키지_않는다() {
        val pending = ArrayList<Runnable>()
        Rec.executor = { pending += it }
        assertTrue(Rec.start(30, meta))
        Rec.step(4)
        Rec.stop()
        assertFalse(Rec.on)
        assertEquals(1, pending.size)
        assertFalse(Rec.start(30, meta)) // 만드는 중 → 거절
        val mid = Rec.state()
        assertFalse(mid.on)
        assertEquals("sid000000001", mid.sid)
        assertEquals("user", mid.why)
        assertEquals(1, mid.rows)
        pending[0].run()
        val done = Rec.state()
        assertEquals(1, done.chunks)
        assertEquals("sid000000001", Rec.pull(0)!!.sid)
        Rec.sidGen = { "sid000000002" }
        assertTrue(Rec.start(30, meta)) // 다 만든 뒤에는 새로 켠다
        assertEquals(0, Rec.state().chunks)
    }

    @Test
    fun 모든_줄이_정수만_담은_한_글자_머리_모양이다() {
        val core = RecCore(clock, 1000)
        core.start(120, RecMeta(15, 1920, 1200, 2000), "s")
        feed(core, 0)
        core.mark(RecFormat.MK_ROUTE, 2, 2)
        core.mark(RecFormat.MK_SEND, 7, 123)
        feed(core, 1)
        core.stop("user")
        val text = RecFormat.formatAll(core.snapshot())
        val lines = text.trimEnd('\n').split('\n')
        assertEquals(1 + 6, lines.size)
        assertEquals("H,1,15,1766000000,1920,1200,2000", lines[0]) // epoch 는 초(13자리 ms 는 줄 모양을 어긴다)
        for (l in lines) assertTrue("줄 모양이 다르다: $l", lineRe.matches(l))
        assertEquals(RecFormat.E_COLS, lines[1].split(',').size - 1)
        assertEquals(RecFormat.P_COLS, lines[2].split(',').size - 1)
        assertEquals(RecFormat.M_COLS, lines[3].split(',').size - 1)
    }

    @Test
    fun 꺼져_있으면_아무것도_적지_않는다() {
        assertFalse(Rec.on)
        Rec.mark(RecFormat.MK_STEP, 1, 0)
        Rec.step(3)
        assertEquals(0, Rec.state().rows)
        assertEquals("", Rec.state().sid)
        val core = RecCore(clock, 10)
        assertFalse(core.beginEvent(0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        core.mark(1, 2, 3)
        assertEquals(0, core.rows)
    }

    @Test
    fun 켜고_끄기_흐름과_조각_가져가기() {
        assertTrue(Rec.start(30, meta))
        assertFalse(Rec.start(30, meta)) // 이미 켜져 있으면 무시
        Rec.step(0) // 1..9 밖은 안 적는다
        Rec.step(10)
        Rec.step(4)
        assertEquals(1, Rec.state().rows)
        Rec.stop()
        val st = Rec.state()
        assertFalse(st.on)
        assertEquals("user", st.why)
        assertEquals("sid000000001", st.sid)
        assertEquals(1, st.chunks)
        val c = Rec.pull(0)!!
        assertEquals(2, c.rows) // H + M 한 줄
        assertTrue(gunzip(c.gz).lines()[1].startsWith("M,"))
        assertEquals(null, Rec.pull(1))
        Rec.drop()
        assertEquals(0, Rec.state().chunks)
    }
}
