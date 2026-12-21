"""설치 시공비 — 내역 창이 '누가 · 언제 고쳤는지' 보이도록 줄마다 붙는 기록(순수 자료 시험, 사장님 12-19).

품목 줄은 ``override_record`` · ``worker_pick_record`` · ``category_pick_record``, AS 줄은 ``record``, 시공자를 지워 뺀 품목
(``cleared``)은 ``record``, 날은 ``fill_override_record`` · ``freight_override_record`` 가 입력 번호로 붙는다. 이름 · 단가는 꾸민 것이다
(저장소 공개).
"""
from __future__ import annotations

from foms.services.installer_pay.days import DayOverride, Extra, compute_days, person_totals
from foms.services.installer_pay.item_picks import CategoryPick, WorkerPick
from foms.services.installer_pay.lines import AsConfirm, LineOverride, build_lines
from foms.services.installer_pay.month_extras import _missing_entry_ids, decorate_people
from foms.services.installer_pay.month_view import _people_rows
from tests.domains._installer_pay_support import AS_DAY, CONFIG, D, M, ROSTER, _as_order, it, od

WHO = "시험 회계"


def _meta(*ids):
    return {i: {"reason": f"까닭{i}", "created_by": WHO, "created_at": f"2026-12-19 14:0{i % 10}", "label": "", "qty": None}
            for i in ids}


def _record(i):
    return {"reason": f"까닭{i}", "created_by": WHO, "created_at": f"2026-12-19 14:0{i % 10}"}


def _rows(orders, meta, **kw):
    lines = build_lines(M, orders, roster=ROSTER, config=CONFIG, **kw)
    days, _checks = compute_days(lines, config=CONFIG, distances_m={o.order_id: 10_000 for o in orders})
    totals = person_totals(lines, days, workers=CONFIG["workers"])
    people = _people_rows(lines, days, totals, {})
    decorate_people(people, meta, cleared=lines.cleared)
    return {p["worker"]: p for p in people}


def _orders():
    return [od(1, it("a", 4, ("이이",)), it("b", 4, ("김일",), name="특수장"), it("c", 4, ("김일",)),
               it("d", 4, ("김일",), name="하프장")),
            _as_order(as_workers=("김일",))]


def test_every_kind_of_edit_gets_its_record_on_the_line():
    picks = [WorkerPick(D, 1, "a", ("김일",), "붙박이장", "4", entry_id=1),
             WorkerPick(D, 1, "c", (), "붙박이장", "4", entry_id=3, cleared=True)]
    cat = [CategoryPick(D, 1, "b", "붙박이장", "특수장", "4", entry_id=2)]
    over = [LineOverride(D, "김일", 1, "d", amount=99_000, entry_id=4)]
    confirms = [AsConfirm(AS_DAY, 9, "김일", "김일", amount=7_000, entry_id=5)]
    rows = _rows(_orders(), _meta(1, 2, 3, 4, 5), worker_picks=picks, category_picks=cat, overrides=over,
                 as_confirms=confirms)
    lines = {ln["item_ref"]: ln for d in rows["김일"]["days"] for ln in d["lines"]}
    assert lines["a"]["worker_pick_record"] == _record(1) and lines["a"]["category_pick_record"] is None
    assert lines["b"]["category_pick_record"] == _record(2) and lines["b"]["worker_pick_record"] is None
    assert lines["d"]["override_record"] == _record(4) and lines["d"]["worker_pick_record"] is None
    assert "c" not in lines   # 뺀 품목은 줄이 없고 cleared 에만 남는다
    assert [c["record"] for c in rows["김일"]["cleared"]] == [_record(3)]
    as_lines = [a for d in rows["김일"]["days"] for a in d["as_lines"]]
    assert [a["record"] for a in as_lines] == [_record(5)]


def test_lines_without_edits_carry_empty_records():
    rows = _rows([od(1, it("a", 4, ("김일",)))], _meta(1))
    [ln] = rows["김일"]["days"][0]["lines"]
    assert (ln["override_record"], ln["worker_pick_record"], ln["category_pick_record"]) == (None, None, None)


def test_record_is_none_when_the_entry_is_not_in_meta():
    picks = [WorkerPick(D, 1, "a", ("김일",), "붙박이장", "4", entry_id=9)]
    rows = _rows([od(1, it("a", 4, ("이이",)))], _meta(1), worker_picks=picks)
    [ln] = rows["김일"]["days"][0]["lines"]
    assert ln["worker_pick_entry_id"] == 9 and ln["worker_pick_record"] is None


def test_day_fill_and_freight_overrides_keep_their_records():
    lines = build_lines(M, [od(1, it("a", 1, ("김일",)))], roster=ROSTER, config=CONFIG)
    days, _ = compute_days(lines, config=CONFIG, distances_m={1: 10_000},
                           day_overrides=[DayOverride(D, "김일", "fill", 11_000, entry_id=7),
                                          DayOverride(D, "김일", "freight", 22_000, entry_id=8)])
    people = _people_rows(lines, days, person_totals(lines, days, workers=CONFIG["workers"]), {})
    decorate_people(people, _meta(7, 8))
    [day] = people[0]["days"]
    assert day["fill_override_record"] == _record(7) and day["freight_override_record"] == _record(8)


def test_extra_carries_its_memo_to_the_screen():
    """추가 금액에 적은 메모(까닭)가 내역 줄에 보이도록 화면으로 넘어간다(사장님 12-21)."""
    lines = build_lines(M, [od(1, it("a", 1, ("김일",)))], roster=ROSTER, config=CONFIG)
    days, _ = compute_days(lines, config=CONFIG, distances_m={1: 10_000},
                           extras=[Extra(D, "김일", 1, None, amount=50_000, entry_id=6)])
    people = _people_rows(lines, days, person_totals(lines, days, workers=CONFIG["workers"]), {})
    decorate_people(people, _meta(6))
    [extra] = people[0]["days"][0]["extras"]
    assert extra["reason"] == "까닭6" and extra["amount"] == 50_000


def test_old_closed_copy_asks_for_the_new_entry_ids():
    """옛 마감 사본(새 기록 칸이 없다)은 시공자 · 분류 · AS 입력 번호도 채울 대상으로 꼽는다."""
    day = {"day": D, "extras": [], "fill_override_record": None,
           "lines": [{"override_entry_id": None, "override_record": None, "worker_pick_entry_id": 11,
                      "category_pick_entry_id": 12}],
           "as_lines": [{"entry_id": 13}]}
    assert _missing_entry_ids([{"days": [day]}]) == {11, 12, 13}
    done = {**day, "lines": [{**day["lines"][0], "worker_pick_record": None, "category_pick_record": None}],
            "as_lines": [{"entry_id": 13, "record": None}]}
    assert _missing_entry_ids([{"days": [done]}]) == set()
