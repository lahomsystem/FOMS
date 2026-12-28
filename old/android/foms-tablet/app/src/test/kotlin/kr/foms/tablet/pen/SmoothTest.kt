package kr.foms.tablet.pen

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.hypot

class SmoothTest {
    private fun s(t: Long, x: Float, y: Float) = PenSample(t, x, y, 0.5f, PenTool.STYLUS)

    private fun run(pts: List<PenSample>): List<PenSample> {
        val sm = Smoother()
        return pts.map(sm::add) + sm.drain()
    }

    @Test
    fun 첫_점과_끝_점은_실제_자리() {
        val pts = listOf(s(0, 0f, 0f), s(4, 1f, 0f), s(8, 1f, 1f), s(12, 2f, 1f), s(16, 3f, 2f))
        val out = run(pts)
        assertEquals(0f, out.first().x, 0f)
        assertEquals(0f, out.first().y, 0f)
        assertEquals(3f, out.last().x, 0f)
        assertEquals(2f, out.last().y, 0f)
        assertEquals(16L, out.last().tMs)
    }

    @Test
    fun 점이_한두_개여도_끝은_실제_자리() {
        assertEquals(listOf(s(0, 5f, 5f)), run(listOf(s(0, 5f, 5f))))
        val two = run(listOf(s(0, 0f, 0f), s(4, 2f, 0f)))
        assertEquals(2f, two.last().x, 0f)
        assertTrue(two.zipWithNext().none { (a, b) -> a.x == b.x && a.y == b.y })
    }

    @Test
    fun 다시_시작하면_앞_획을_잊는다() {
        val sm = Smoother()
        sm.add(s(0, 100f, 100f))
        sm.add(s(4, 101f, 100f))
        sm.reset()
        assertEquals(0f, sm.add(s(10, 0f, 0f)).x, 0f)
    }

    /** 12-10 원자료: 꺾임이 절반 넘게 줄고, 평균 뒤처짐은 3px 안. */
    @Test
    fun 기기_원자료에서_계단이_줄고_뒤처짐은_작다() {
        val stream = checkNotNull(javaClass.classLoader!!.getResourceAsStream("pen/max_20261210.csv"))
        val lines = stream.bufferedReader(Charsets.UTF_8).readLines().drop(1).filter { it.isNotBlank() }
        val strokes = ArrayList<MutableList<PenSample>>()
        var cur: MutableList<PenSample>? = null
        for (line in lines) {
            val c = line.split(',')
            if (c[0] != "보통 획 20" && c[0] != "손날 대고 쓰기") continue
            if (c[4] != "STYLUS") continue
            val p = PenSample(c[1].toLong(), c[5].toFloat(), c[6].toFloat(), c[7].toFloat(), PenTool.STYLUS)
            if (c[2] == "DOWN") cur = mutableListOf<PenSample>().also { strokes += it }
            if (p.pressure >= 0.09f) cur?.add(p)
            if (c[2] == "UP") cur = null
        }
        val used = strokes.filter { it.size > 8 }
        assertTrue(used.size >= 30)
        var rawJag = 0.0
        var smJag = 0.0
        var lag = 0.0
        var lagN = 0
        for (st in used) {
            val sm = Smoother()
            val out = st.map(sm::add)
            rawJag += jag(st)
            smJag += jag(out + sm.drain())
            for (i in st.indices) { lag += hypot(st[i].x - out[i].x, st[i].y - out[i].y); lagN++ }
        }
        rawJag /= used.size
        smJag /= used.size
        val meanLag = lag / lagN
        println("\n[다듬기 N=${Smooth.N}] 획 ${used.size} | 꺾임 %.3f → %.3f | 평균 뒤처짐 %.2fpx".format(rawJag, smJag, meanLag))
        assertTrue(smJag < rawJag * 0.5)
        assertTrue(meanLag < 3.0)
    }

    private fun jag(p: List<PenSample>): Double {
        if (p.size < 3) return 0.0
        var sum = 0.0
        for (i in 1 until p.size - 1) {
            sum += hypot(p[i + 1].x - 2 * p[i].x + p[i - 1].x, p[i + 1].y - 2 * p[i].y + p[i - 1].y).toDouble()
        }
        return sum / (p.size - 2)
    }
}
