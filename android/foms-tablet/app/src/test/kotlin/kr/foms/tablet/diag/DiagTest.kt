package kr.foms.tablet.diag

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DiagTest {
    private val key = Regex("^[a-z]{1,8}$")
    private val str = Regex("^[a-z0-9_.-]{1,24}$")

    /** 서버(pen_log.py) 규칙을 시험 안에서 따로 한 번 더 적어 본다(DiagRules 를 믿지 않고). */
    private fun assertServerRules(m: Map<String, Any?>) {
        assertTrue("키 ${m.size}개", m.size in 1..40)
        for ((k, v) in m) {
            assertTrue("키 '$k'", key.matches(k))
            when (v) {
                is String -> assertTrue("$k 글자 값 '$v'", str.matches(v))
                is Number -> assertTrue("$k 수 $v", v.toDouble().isFinite())
                is List<*> -> {
                    assertTrue("$k 목록 ${v.size}개", v.size in 1..64)
                    assertTrue("$k 목록에 수가 아닌 것", v.all { it is Number })
                }
                else -> throw AssertionError("$k 값의 꼴이 이상함: $v")
            }
        }
        assertTrue(DiagRules.valid(m))
        val json = DiagJson.write(m)
        assertFalse("지수 표기 $json", Regex("\\d[eE][-+]?\\d").containsMatchIn(json))
    }

    private fun diagSummary(samples: Int = 300): Map<String, Any> {
        val d = DiagStroke(DiagSummary.devTag("Max Pro 12 (Alldocube)/중국"))
        d.begin("손날 대고 쓰기", eraser = false)
        d.pointer(isFinger = true, touchMajor = 41.25f)
        for (i in 0 until samples) {
            val p = when {
                i < 3 -> 0.04f
                i > samples - 4 -> 0.05f
                else -> 0.3f + (i % 7) * 0.01f
            }
            d.sample(1000L + i * 4, 100f + i * 1.5f, 200f + (i % 5), p)
            d.pointer(isFinger = false, touchMajor = 0f)
        }
        return checkNotNull(d.end(canceled = false))
    }

    @Test
    fun 진단_획_요약은_서버_규칙에_맞는다() {
        val m = diagSummary()
        assertServerRules(m)
        assertEquals("diag", m["src"])
        assertEquals("maxpro12alldocube", m["dev"])
        assertEquals("palm", m["ph"])
        assertEquals("stylus", m["tool"])
        assertEquals(300, m["n"])
        assertEquals(1196L, m["ms"])
        assertEquals(64, (m["p"] as List<*>).size)
        assertEquals(64, (m["d"] as List<*>).size)
        assertEquals("save", m["gate"])
        assertEquals(3, m["tail"])
        assertEquals(1, m["fing"])
        assertEquals(41.3, m["tmaj"])
        assertEquals(0.04, m["pmin"])
        // 키 · 값 순서 그대로 JSON 이 된다
        assertTrue(DiagJson.write(m).startsWith("{\"src\":\"diag\",\"dev\":\"maxpro12alldocube\",\"ph\":\"palm\""))
    }

    @Test
    fun 짧은_획_헛선_취소_획도_규칙에_맞는다() {
        val one = DiagStroke("x")
        one.begin("없음", eraser = true)
        one.sample(1, 1f, 1f, 0.01f)
        val m = checkNotNull(one.end(canceled = false))
        assertServerRules(m)
        assertEquals("none", m["ph"])
        assertEquals("eraser", m["tool"])
        assertEquals("drop", m["gate"])
        assertEquals(0, m["fing"])
        assertFalse("표본 하나면 d 가 없다", m.containsKey("d"))

        val c = DiagStroke("x")
        c.begin("보통 획 20", eraser = false)
        c.sample(1, 1f, 1f, 0.5f)
        c.sample(2, 3f, 1f, 0.5f)
        val mc = checkNotNull(c.end(canceled = true))
        assertServerRules(mc)
        assertEquals("drop", mc["gate"])
        assertEquals("normal", mc["ph"])

        val empty = DiagStroke("x")
        empty.begin("펜 단추", eraser = false)
        assertNull(empty.end(canceled = false))
    }

    @Test
    fun 앱_잉크_요약은_서버_규칙에_맞는다() {
        val m = DiagSummary.app(true, 120, 480L, 0.87654f, 2, 3.456f, 1, joined = true)
        assertServerRules(m)
        assertEquals(mapOf<String, Any>(
            "src" to "app", "gate" to "save", "n" to 120, "ms" to 480L, "pmax" to 0.877,
            "tail" to 2, "tailpx" to 3.5, "held" to 1, "stitch" to 1,
            "len" to 0.0, "box" to 0.0, "gapms" to -1L,
        ), m)
        assertServerRules(m + ("ack" to 0))
        assertEquals(
            "{\"src\":\"app\",\"gate\":\"save\",\"n\":120,\"ms\":480,\"pmax\":0.877,\"tail\":2,\"tailpx\":3.5,\"held\":1,\"stitch\":1,\"len\":0,\"box\":0,\"gapms\":-1}",
            DiagJson.write(m),
        )
    }

    @Test
    fun 다시_눌러_끊은_앞_획은_cut_1_을_적는다() {
        val m = DiagSummary.app(true, 40, 200L, 0.5f, 3, 12f, 0, joined = false, cut = true)
        assertServerRules(m)
        assertEquals(1, m["cut"])
        assertEquals(null, DiagSummary.app(true, 40, 200L, 0.5f, 0, 0f, 0, joined = false)["cut"])
    }

    @Test
    fun 앱_잉크_요약에_움직인_길이_범위_간격_기기를_적는다() {
        val m = DiagSummary.app(false, 3, 17L, 0.0256f, 0, 0f, 0, joined = false,
            lenPx = 4.26f, boxPx = 3.04f, gapMs = 240L, model = DiagSummary.devTag("BT1226SS"))
        assertServerRules(m)
        assertEquals("drop", m["gate"])
        assertEquals(4.3, m["len"])
        assertEquals(3.0, m["box"])
        assertEquals(240L, m["gapms"])
        assertEquals("bt1226ss", m["mdl"])
    }

    @Test
    fun 기기_이름과_차례_이름() {
        assertEquals("sm-x200", DiagSummary.devTag("SM-X200"))
        assertEquals("unknown", DiagSummary.devTag(null))
        assertEquals("unknown", DiagSummary.devTag("한글만"))
        assertEquals(24, DiagSummary.devTag("a".repeat(40)).length)
        assertEquals(
            listOf("hover", "normal", "quick", "palm", "button"),
            DiagSummary.PHASE_CODES.values.toList(),
        )
        assertEquals("none", DiagSummary.phaseCode("아무거나"))
    }

    @Test
    fun 규칙을_어긴_요약은_줄에_넣지_않는다() {
        val q = DiagQueueCore()
        assertFalse(q.add(mapOf("Src" to "app")))
        assertFalse(q.add(mapOf("toolongkey" to 1)))
        assertFalse(q.add(mapOf("src" to "App")))
        assertFalse(q.add(mapOf("p" to List(65) { 0.1 })))
        assertFalse(q.add(mapOf("p" to emptyList<Double>())))
        assertFalse(q.add((1..41).associate { "k" + "abcdefghijklmnopqrstuvwxyz"[it % 26] + "abcdefghijklmnopqrstuvwxyz"[it / 26] to 1 }))
        assertFalse(q.add(mapOf("ms" to Double.NaN)))
        assertEquals(7L, q.rejected)
        assertEquals(0, q.remaining)
    }

    @Test
    fun 줄은_2000획까지_넘치면_오래된_것부터_버린다() {
        val q = DiagQueueCore()
        for (i in 0 until 2005) assertTrue(q.add(mapOf("n" to i)))
        assertEquals(2000, q.remaining)
        assertEquals(5L, q.dropped)
        assertEquals(5, q.take(0)!!.first()["n"])
    }

    @Test
    fun 묶음은_20획까지_2초에_하나() {
        val q = DiagQueueCore()
        var added = 0
        q.onAdded = { added++ }
        assertEquals(-1L, q.waitMs(0))
        assertNull(q.take(0))
        for (i in 0 until 45) q.add(mapOf("n" to i))
        assertEquals(45, added)

        assertEquals(0L, q.waitMs(10_000))
        val b1 = q.take(10_000)!!
        assertEquals(20, b1.size)
        assertEquals(0, b1.first()["n"])
        assertEquals(20L, q.sent)
        assertEquals(25, q.remaining)

        // 2초가 지나기 전에는 내주지 않는다
        assertEquals(1L, q.waitMs(11_999))
        assertNull(q.take(11_999))
        assertEquals(2000L, q.waitMs(10_000))

        val b2 = q.take(12_000)!!
        assertEquals(20, b2.size)
        assertEquals(20, b2.first()["n"])
        assertNull(q.take(13_000))
        val b3 = q.take(14_000)!!
        assertEquals(5, b3.size)
        assertEquals(45L, q.sent)
        assertEquals(0, q.remaining)
        assertEquals(-1L, q.waitMs(99_000))

        // 보낸 묶음을 JSON 으로: 20획 · 지수 없음
        val json = DiagJson.write(mapOf("t" to "diag", "strokes" to b1))
        assertTrue(json.startsWith("{\"t\":\"diag\",\"strokes\":[{\"n\":0},"))
    }

    @Test
    fun 직렬화기() {
        assertEquals(
            "{\"a\":\"x\\\"y\\\\\\n\\u2028\",\"b\":[1,0.5,0,-2.25],\"c\":null,\"d\":true,\"e\":0.0001}",
            DiagJson.write(linkedMapOf("a" to "x\"y\\\n ", "b" to listOf(1, 0.5, 0.0, -2.25f), "c" to null, "d" to true, "e" to 0.0001)),
        )
    }
}
