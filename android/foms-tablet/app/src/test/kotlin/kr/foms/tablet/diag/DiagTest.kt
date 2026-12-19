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

    /** 0.3.9: 줄에 넣은 요약의 p · d 가 다음 획에 덮여 쓰이면 안 된다(12-18 운영 기록에서 같은 p 가 여러 획에 찍힘). */
    @Test
    fun `앞 획 요약의 점 목록은 다음 획이 덮어쓰지 않는다`() {
        val d = DiagStroke("t1201")
        d.begin("보통 획 20", eraser = false)
        for (i in 0 until 5) d.sample(i * 5L, i * 3f, 0f, 0.3f)
        val first = d.end(canceled = false, endAct = "up")!!
        val p1 = (first["p"] as List<*>).toList()
        val d1 = (first["d"] as List<*>).toList()
        d.begin("보통 획 20", eraser = false)
        for (i in 0 until 5) d.sample(100 + i * 5L, 0f, i * 9f, 0.7f)
        d.end(canceled = false, endAct = "up")
        assertEquals(p1, first["p"])
        assertEquals(d1, first["d"])
        assertEquals("up", first["end"])
    }

    /** 0.3.9: 창 전체 기록 — 손바닥(5)이 펜보다 먼저 닿아 있었으면 wat 0, 종류 글자 p · s. */
    @Test
    fun `창 기록은 손바닥 종류와 크기와 닿은 때를 적는다`() {
        WinTouch.begin(1000L)
        WinTouch.note(1000L, intArrayOf(5, 2), floatArrayOf(180f, 0f), downIndex = 1, canceled = false)
        WinTouch.note(1040L, intArrayOf(5, 2, 1), floatArrayOf(200f, 0f, 30f), downIndex = 2, canceled = false)
        WinTouch.note(1090L, intArrayOf(5, 2), floatArrayOf(190f, 0f), downIndex = -1, canceled = true)
        val f = WinTouch.fields()
        assertEquals(3, f["wpc"])
        assertEquals("fsp", f["wtt"])
        assertEquals(200.0, f["wmaj"])
        assertEquals(0L, f["wat"])
        assertEquals(1, f["wdn"])
        assertEquals(1, f["wcx"])
        val d = DiagStroke("t1201")
        d.begin("손날 대고 쓰기", eraser = false)
        d.sample(1000L, 0f, 0f, 0.3f)
        d.sample(1010L, 1f, 0f, 0.3f)
        assertServerRules(d.end(canceled = false, endAct = "pup")!!)
    }

    @Test
    fun `창 기록은 펜만 닿았으면 wat 이 없다`() {
        WinTouch.begin(5L)
        WinTouch.note(5L, intArrayOf(2), floatArrayOf(0f), downIndex = 0, canceled = false)
        val f = WinTouch.fields()
        assertEquals("s", f["wtt"])
        assertEquals(0, f["wdn"])
        assertNull(f["wat"])
    }

    /** 0.4.0: 앞 펜 UP 뒤 ms(upms) · 앞 획 끝 점에서 뛴 거리(jump) · 이어 붙였나(stch). 기본값이면 칸이 없다. */
    @Test
    fun `앱 잉크 요약에 HOVER 사이 기록을 붙여도 서버 규칙에 맞는다`() {
        PenGap.up(1000L)
        PenGap.hover(1010L, PenGap.ENTER)
        PenGap.hover(1100L, PenGap.EXIT)
        val m = DiagSummary.app(true, 18, 95L, 0.34f, 8, 0f, 0, joined = false, upMs = 282L, jumpPx = 12.2f) +
            WinTouch.fields() + PenGap.down(1282L)
        assertServerRules(m)
        assertEquals(2, m["hv"])
        assertEquals(182L, m["hvl"])
    }

    @Test
    fun `앱 잉크 요약에 이어 붙이기 칸을 적는다`() {
        val m = DiagSummary.app(true, 12, 60L, 0.195f, 0, 0f, 0, joined = false,
            gapMs = 35L, upMs = 35L, jumpPx = 6.04f, stitched = true)
        assertServerRules(m)
        assertEquals(35L, m["upms"])
        assertEquals(6.0, m["jump"])
        assertEquals(1, m["stch"])
        val plain = DiagSummary.app(false, 3, 17L, 0.1f, 0, 0f, 0, joined = false)
        assertNull(plain["upms"])
        assertNull(plain["jump"])
        assertNull(plain["stch"])
        // 첫 획(앞 UP 없음)이라도 jump 는 0 이상이면 적고, 숫자가 아니면 뺀다
        val first = DiagSummary.app(true, 3, 17L, 0.3f, 0, 0f, 0, joined = false, jumpPx = 0f)
        assertEquals(0.0, first["jump"])
        assertNull(first["upms"])
        assertNull(DiagSummary.app(true, 3, 17L, 0.3f, 0, 0f, 0, joined = false, jumpPx = Float.NaN)["jump"])
    }

    @Test
    fun `진단 획 요약에 앞 펜 UP 뒤 ms 와 뛴 거리를 적는다`() {
        val d = DiagStroke("t1201")
        d.begin("보통 획 20", eraser = false)
        for (i in 0 until 5) d.sample(i * 10L, i * 4f, 0f, 0.3f)
        val first = d.end(canceled = false, endAct = "up")!!
        assertNull(first["upms"])
        assertNull(first["jump"])
        // 펜을 떼고 45ms 뒤, 앞 획 끝(16, 0)에서 (19, 4) 로 5px 떨어져 다시 닿음
        d.begin("보통 획 20", eraser = false)
        d.sample(85L, 19f, 4f, 0.1f)
        d.sample(95L, 21f, 4f, 0.12f)
        val second = d.end(canceled = false, endAct = "up")!!
        assertServerRules(second)
        assertEquals(45L, second["upms"])
        assertEquals(5.0, second["jump"])
        assertEquals("drop", second["gate"])
        // 버려진 획은 끝 점이 안 되니 셋째 획의 jump 는 여전히 첫 획 끝에서 잰다
        d.begin("보통 획 20", eraser = false)
        d.sample(200L, 16f, 10f, 0.4f)
        val third = d.end(canceled = false, endAct = "up")!!
        assertEquals(105L, third["upms"])
        assertEquals(10.0, third["jump"])
    }
}
