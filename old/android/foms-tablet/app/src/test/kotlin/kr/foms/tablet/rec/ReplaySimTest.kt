package kr.foms.tablet.rec

import kr.foms.tablet.pen.PenGateConfig
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

/**
 * [ReplaySim] 시험. 손으로 만든 짧은 녹화로, 모의가 앱과 같은 판단 줄(M)을 만드는지 본다.
 * 기대값은 PenGate 규칙(on 0.09 · confirm 0.2 · 다듬기 3점 · 끝에서 2점 더)에서 손으로 셈한 것이다.
 */
class ReplaySimTest {
    private class Pt(val pid: Int, val tool: Int, val x: Float, val y: Float, val p: Float, val t: Long)

    /** 녹화 글을 짓는 도구. 사건 번호(seq)는 E 줄마다 1 씩 오른다. */
    private class Rb {
        val lines = ArrayList<String>()
        var seq = 0L

        init {
            lines += "H,1,15,1766000000,1920,1200,2000"
        }

        fun ev(
            action: Int, et: Long, rows: List<Pt>, aidx: Int = 0, flags: Int = 0, layer: Int = 0,
            hist: List<List<Pt>> = emptyList(), pc: Int = rows.size,
        ): Long {
            seq++
            lines += "E,$seq,$layer,$et,$et,$et,$action,$aidx,$pc,${hist.size},$flags,4098,7,0,0"
            hist.forEachIndexed { h, hr -> hr.forEach { lines += prow(h, it) } }
            rows.forEach { lines += prow(hist.size, it) }
            return seq
        }

        private fun prow(hi: Int, q: Pt): String =
            "P,$seq,$hi,${q.t},${q.pid},${q.tool},${q.x.toRawBits()},${q.y.toRawBits()},${q.p.toRawBits()},0,0,0,0,0,0,12,0,0,0"

        fun mark(evseq: Long, code: Int, a: Int, b: Int) {
            lines += "M,0,$evseq,$code,$a,$b"
        }

        fun text(): String = lines.joinToString("\n") + "\n"
    }

    private fun pen(x: Float, p: Float, t: Long, pid: Int = 0, tool: Int = 2) = Pt(pid, tool, x, 100f, p, t)

    /**
     * 정상 획 하나: DOWN 0.0625 · 0.125 · 0.5 · 0.5 · UP 0.375, 간격 10ms. 길잡이는 잉크.
     * useHist 면 둘째 · 셋째 표본을 한 MOVE 의 지난 표본 + 현재로 묶는다(같은 결과여야 한다).
     * 돌려주는 값: 마지막(UP) 사건 번호.
     */
    private fun strokeA(rb: Rb, t0: Long, useHist: Boolean = false): Long {
        val d = rb.ev(0, t0, listOf(pen(10f, 0.0625f, t0)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        if (useHist) {
            rb.ev(2, t0 + 20, listOf(pen(30f, 0.5f, t0 + 20)), hist = listOf(listOf(pen(20f, 0.125f, t0 + 10))))
        } else {
            rb.ev(2, t0 + 10, listOf(pen(20f, 0.125f, t0 + 10)))
            rb.ev(2, t0 + 20, listOf(pen(30f, 0.5f, t0 + 20)))
        }
        rb.ev(2, t0 + 30, listOf(pen(40f, 0.5f, t0 + 30)))
        return rb.ev(1, t0 + 40, listOf(pen(50f, 0.375f, t0 + 40)))
    }

    private fun run(
        text: String,
        gate: PenGateConfig = ReplaySim.WEB_GATE,
        tool: SimTool = SimTool.PEN,
    ): Pair<ReplaySim, List<PMark>> {
        val sim = ReplaySim(gate, tool)
        return sim to sim.replay(RecParse.parse(text))
    }

    private fun key(m: PMark) = "${markName(m.code)}(${m.a},${m.b})"

    private fun keys(marks: List<PMark>, evseq: Long) = marks.filter { it.evseq == evseq }.map(::key)

    // ── 읽기 ──

    @Test
    fun parse_header_events_samples_marks() {
        val rb = Rb()
        val d = rb.ev(0, 100, listOf(pen(12.5f, 0.25f, 100)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        rb.ev(7, 105, listOf(pen(13.5f, 0f, 105)), layer = 1)
        val rec = RecParse.parse(rb.text())
        assertEquals(listOf(1L, 15L, 1766000000L, 1920L, 1200L, 2000L), rec.header)
        assertEquals(2, rec.events.size)
        val e = rec.events[0]
        assertEquals(0, e.layer)
        assertEquals(0, e.action)
        assertEquals(1, e.current().size)
        assertEquals(12.5f, e.current()[0].x, 0f)
        assertEquals(100f, e.current()[0].y, 0f)
        assertEquals(0.25f, e.current()[0].p, 0f)
        assertEquals(12, e.current()[0].dist)
        assertEquals(1, rec.events[1].layer)
        assertEquals(listOf(PMark(0, 1, RecFormat.MK_ROUTE, 2, 2)), rec.marks)
    }

    @Test
    fun parse_history_rows_use_hi() {
        val rb = Rb()
        rb.ev(2, 20, listOf(pen(30f, 0.5f, 20)), hist = listOf(listOf(pen(20f, 0.125f, 10))))
        val e = RecParse.parse(rb.text()).events[0]
        assertEquals(2, e.samples.size)
        assertEquals(1, e.hist)
        assertEquals(1, e.current().size)
        assertEquals(0.5f, e.current()[0].p, 0f)
        assertEquals(0.125f, e.samples.first { it.hi == 0 }.p, 0f)
    }

    @Test
    fun parse_strict_rejects_bad_lines_and_lenient_skips() {
        val good = Rb().also { it.ev(0, 1, listOf(pen(1f, 0.5f, 1))) }.text()
        val bad = good + "E,1,2\nX,1\n"
        try {
            RecParse.parse(bad)
            fail("틀린 줄을 받으면 안 된다")
        } catch (e: IllegalArgumentException) {
            assertTrue(e.message!!.contains("째 줄"))
        }
        assertEquals(1, RecParse.parse(bad, strict = false).events.size)
    }

    // ── 모의: 판단 줄 ──

    @Test
    fun normal_stroke_marks() {
        val rb = Rb()
        val up = strokeA(rb, 100)
        val (sim, marks) = run(rb.text())
        assertTrue(sim.errors.toString(), sim.errors.isEmpty())
        // 첫 사건(DOWN): 새 획 · 앞 펜 UP 없음
        assertEquals(listOf("SEG_START(1,-1)"), keys(marks, 1))
        // 확정은 세 번째 표본(0.5)에서: 점 둘(0.125 · 0.5)을 한꺼번에 낸다
        assertEquals(listOf("ALIVE(3,500)"), keys(marks, 3))
        // UP: 표본 5개 · 그린 점 4개 + 끝 다듬기 2개 = 6
        assertEquals(listOf("SAVE(5,0)", "SEND(1,6)"), keys(marks, up))
        assertEquals(4, marks.size)
    }

    @Test
    fun history_samples_feed_like_separate_events() {
        val a = Rb().also { strokeA(it, 100) }
        val b = Rb().also { strokeA(it, 100, useHist = true) }
        val ka = run(a.text()).second.map { key(it) }
        val kb = run(b.text()).second.map { key(it) }
        assertEquals(ka, kb)
        assertEquals(4, kb.size)
    }

    @Test
    fun second_stroke_reports_gap_since_previous_up_and_weak_stroke_is_dropped() {
        val rb = Rb()
        strokeA(rb, 100) // UP 은 140
        val d = rb.ev(0, 300, listOf(pen(10f, 0.0625f, 300)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        rb.ev(2, 310, listOf(pen(11f, 0.0625f, 310)))
        val up = rb.ev(1, 320, listOf(pen(12f, 0.0625f, 320)))
        val (_, marks) = run(rb.text())
        assertEquals(listOf("SEG_START(1,160)"), keys(marks, d))
        assertEquals(listOf("DROP(3,62)"), keys(marks, up))
        assertEquals(6, marks.size)
    }

    @Test
    fun pen_pressure_dip_then_far_repress_cuts_the_stroke() {
        val rb = Rb()
        val d = rb.ev(0, 0, listOf(pen(10f, 0.5f, 0)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        rb.ev(2, 10, listOf(pen(20f, 0.5f, 10)))
        rb.ev(2, 20, listOf(pen(22f, 0.0625f, 20)))
        val cutAt = rb.ev(2, 30, listOf(pen(200f, 0.5f, 30)))
        val up = rb.ev(1, 40, listOf(pen(210f, 0.5f, 40)))
        val (sim, marks) = run(rb.text())
        assertTrue(sim.errors.toString(), sim.errors.isEmpty())
        assertEquals(listOf("SEG_START(1,-1)", "ALIVE(1,500)"), keys(marks, d))
        assertEquals(
            listOf("CUT(3,500)", "SAVE(3,1)", "SEND(1,4)", "SEG_START(0,10)", "ALIVE(1,500)"),
            keys(marks, cutAt),
        )
        assertEquals(listOf("SAVE(2,0)", "SEND(2,4)"), keys(marks, up))
    }

    @Test
    fun revive_inside_distance_does_not_cut() {
        val rb = Rb()
        val d = rb.ev(0, 0, listOf(pen(10f, 0.5f, 0)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        rb.ev(2, 10, listOf(pen(20f, 0.0625f, 10)))
        rb.ev(2, 20, listOf(pen(24f, 0.5f, 20))) // 보류 경로 10 + 4 → 14 > 10 이라 끊김
        val strict = run(rb.text()).second
        assertTrue(strict.any { it.code == RecFormat.MK_CUT })
        val loose = run(rb.text(), gate = PenGateConfig(reviveMaxPx = 60f)).second
        assertFalse(loose.any { it.code == RecFormat.MK_CUT })
    }

    @Test
    fun canceled_flag_on_up_and_cancel_action_mark_cancel() {
        val rb = Rb()
        val d = rb.ev(0, 0, listOf(pen(10f, 0.5f, 0)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        rb.ev(2, 10, listOf(pen(20f, 0.5f, 10)))
        val flagged = rb.ev(1, 25, listOf(pen(30f, 0.5f, 25)), flags = 0x20)
        val d2 = rb.ev(0, 100, listOf(pen(10f, 0.5f, 100)))
        rb.mark(d2, RecFormat.MK_ROUTE, 2, 2)
        val canc = rb.ev(3, 140, listOf(pen(10f, 0.5f, 140)))
        val (_, marks) = run(rb.text())
        assertEquals(listOf("CANCEL(2,25)"), keys(marks, flagged))
        assertEquals(listOf("SEG_START(1,75)", "ALIVE(1,500)"), keys(marks, d2))
        assertEquals(listOf("CANCEL(1,40)"), keys(marks, canc))
    }

    @Test
    fun missing_pen_pointer_on_move_marks_pen_lost() {
        val rb = Rb()
        val d = rb.ev(0, 0, listOf(pen(10f, 0.5f, 0, pid = 3)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        val lost = rb.ev(2, 10, listOf(Pt(5, 1, 50f, 50f, 0.3f, 10)))
        val (_, marks) = run(rb.text())
        assertEquals(listOf("PEN_LOST(3,1)"), keys(marks, lost))
    }

    @Test
    fun web_route_and_finger_make_no_marks() {
        val rb = Rb()
        val d = rb.ev(0, 0, listOf(pen(10f, 0.5f, 0)))
        rb.mark(d, RecFormat.MK_ROUTE, 0, 2) // 웹으로 감(영역 밖 등)
        rb.ev(2, 10, listOf(pen(20f, 0.5f, 10)))
        rb.ev(1, 20, listOf(pen(20f, 0.5f, 20)))
        val f = rb.ev(0, 100, listOf(Pt(1, 1, 5f, 5f, 0.5f, 100)))
        rb.mark(f, RecFormat.MK_ROUTE, 1, 1) // 손가락 버림
        rb.ev(1, 120, listOf(Pt(1, 1, 5f, 5f, 0.5f, 120)))
        assertTrue(run(rb.text()).second.isEmpty())
    }

    @Test
    fun non_drawing_tool_saves_without_send() {
        val rb = Rb()
        strokeA(rb, 100)
        val (_, marks) = run(rb.text(), tool = SimTool.ERASER)
        assertEquals(listOf("SEG_START(1,-1)", "ALIVE(3,500)", "SAVE(5,4)"), marks.map(::key))
    }

    @Test
    fun open_segment_cleared_on_close_mark() {
        val rb = Rb()
        val d = rb.ev(0, 0, listOf(pen(10f, 0.5f, 0, pid = 2)))
        rb.mark(d, RecFormat.MK_ROUTE, 2, 2)
        val m = rb.ev(2, 10, listOf(pen(20f, 0.5f, 10, pid = 2)))
        rb.mark(m, RecFormat.MK_OPEN_CLEARED, 2, 2)
        rb.ev(1, 20, listOf(pen(30f, 0.5f, 20, pid = 2)))
        val (_, marks) = run(rb.text())
        assertEquals(listOf("OPEN_CLEARED(2,2)"), keys(marks, m))
        assertEquals(3, marks.size)
    }

    @Test
    fun injected_gate_changes_decision() {
        val rb = Rb()
        val up = strokeA(rb, 100)
        // 확정 문턱 0.6: 최대 필압 0.5 인 획은 끝내 살아나지 못하고 버려진다
        val (_, marks) = run(rb.text(), gate = PenGateConfig(confirmThreshold = 0.6f))
        assertEquals(listOf("SEG_START(1,-1)", "DROP(5,500)"), marks.map(::key))
        assertEquals(listOf("DROP(5,500)"), keys(marks, up))
    }

    @Test
    fun event_on_other_layer_is_ignored() {
        val rb = Rb()
        strokeA(rb, 100)
        rb.ev(7, 150, listOf(pen(55f, 0f, 150)), layer = 1)
        val (sim, marks) = run(rb.text())
        assertTrue(sim.errors.isEmpty())
        assertEquals(4, marks.size)
    }

    // ── 맞춰 보기 ──

    private fun recordedFromSim(extra: (Rb, Long) -> Unit = { _, _ -> }): Pair<String, Long> {
        val rb = Rb()
        val up = strokeA(rb, 100)
        // 앱이 적은 판단 줄(정답)
        rb.mark(1, RecFormat.MK_SEG_START, 1, -1)
        rb.mark(3, RecFormat.MK_ALIVE, 3, 500)
        rb.mark(up, RecFormat.MK_SAVE, 5, 0)
        rb.mark(up, RecFormat.MK_SEND, 1, 6)
        extra(rb, up)
        return rb.text() to up
    }

    @Test
    fun agreement_is_100_percent_when_marks_equal_and_inputs_are_ignored() {
        val (text, up) = recordedFromSim { rb, u ->
            rb.mark(u, RecFormat.MK_ACK, 1, 1)
            rb.mark(1, RecFormat.MK_STEP, 1, 0)
        }
        val rec = RecParse.parse(text)
        val sim = ReplaySim().replay(rec)
        val report = ReplayCompare.compare(rec.marks, sim)
        assertEquals(100.0, report.agreementPct, 0.0)
        assertEquals(4, report.recorded)
        assertEquals(4, report.sim)
        assertEquals(4, report.exact)
        assertTrue(report.mismatches.isEmpty())
        assertTrue(up > 0)
    }

    @Test
    fun agreement_drops_on_value_difference_and_names_the_mark() {
        val (text, up) = recordedFromSim()
        val tampered = text.replace("M,0,$up,${RecFormat.MK_SEND},1,6", "M,0,$up,${RecFormat.MK_SEND},1,7")
        assertFalse(tampered == text)
        val rec = RecParse.parse(tampered)
        val report = ReplayCompare.compare(rec.marks, ReplaySim().replay(rec))
        assertEquals(75.0, report.agreementPct, 0.0)
        assertEquals(1, report.valueDiff)
        assertEquals(1, report.perCode.getValue(RecFormat.MK_SEND).valueDiff)
        assertTrue(report.mismatches.single().contains("SEND(1,7)"))
        assertTrue(report.mismatches.single().contains("SEND(1,6)"))
        assertTrue(report.lines().first().startsWith("일치 75.0%"))
    }

    @Test
    fun agreement_counts_marks_only_one_side_has() {
        val (text, _) = recordedFromSim { rb, u -> rb.mark(u, RecFormat.MK_CUT, 9, 9) }
        val rec = RecParse.parse(text)
        val report = ReplayCompare.compare(rec.marks, ReplaySim().replay(rec))
        // 기록 5줄 · 모의 4줄 · 맞음 4줄 → 4/5
        assertEquals(80.0, report.agreementPct, 0.0)
        assertEquals(5, report.recorded)
        assertEquals(4, report.sim)
        assertTrue(report.mismatches.single().contains("기록에만"))
        assertEquals(100.0, ReplayCompare.compare(emptyList(), emptyList()).agreementPct, 0.0)
    }

    // ── 문턱만 돌리기 ──

    @Test
    fun gate_only_replay_scores_strokes_and_accepts_other_rules() {
        val rb = Rb()
        strokeA(rb, 100)
        rb.ev(0, 300, listOf(pen(10f, 0.0625f, 300)))
        rb.ev(2, 310, listOf(pen(11f, 0.0625f, 310)))
        rb.ev(1, 320, listOf(pen(12f, 0.0625f, 320)))
        val rec = RecParse.parse(rb.text())
        val base = GateReplay.strokes(rec)
        assertEquals(2, base.size)
        assertTrue(base[0].saved)
        assertEquals(5, base[0].samples)
        assertEquals(4, base[0].drawn)
        assertEquals(0.5f, base[0].maxPressure, 0f)
        assertFalse(base[1].saved)
        assertEquals(0, base[1].drawn)
        val strict = GateReplay.strokes(rec, PenGateConfig(confirmThreshold = 0.6f))
        assertEquals(listOf(false, false), strict.map { it.saved })
    }
}
