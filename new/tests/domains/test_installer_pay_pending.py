"""자수를 못 읽은 품목('사진참조' 등)이 내역 창에 '자수를 못 읽음' 줄로 보이는 자료 시험.

보이기만 한다 — 합계 · 자수 합 · 확인 필요 건수는 이 자료가 없던 때와 같아야 한다. 공용 준비물은 ``_installer_pay_support.py``.
"""
from __future__ import annotations

from foms.services.installer_pay.lines import REASON_ZERO_UNITS, Dismissal, LineOverride
from foms.services.installer_pay.month_extras import decorate_people
from foms.services.installer_pay.month_view import _people_rows
from tests.domains._installer_pay_support import D, calc, it, od, person

BOTH = ("김일", "이이")
INFO = {1: {"customer_name": "시험 고객", "address": "시험 주소"}}


def _order():
    """품목 4개 — 숫자 2개 · 못 읽은 2개, 시공자는 두 분."""
    return od(1, it("n1", 4, BOTH), it("p1", 0, BOTH, name="붙박이장 사진"), it("n2", 2, BOTH, name="하프장"),
              it("p2", 0, BOTH, name="하프장 사진"))


def _only_numbers():
    return od(1, it("n1", 4, BOTH), it("n2", 2, BOTH, name="하프장"))


def _rows(c, info=None):
    people = _people_rows(c.lines, c.days, c.people, info or INFO)
    decorate_people(people, {}, cleared=c.lines.cleared, info=info or INFO, pending=c.lines.pending)
    return {p["worker"]: p for p in people}


def _pending(rows, worker):
    return [x for d in rows[worker]["days"] for x in d["pending"]]


def test_pending_listed_for_each_worker_with_customer_columns():
    rows = _rows(calc([_order()]))
    for worker in BOTH:
        got = _pending(rows, worker)
        assert [(x["order_id"], x["item_ref"], x["item_name"]) for x in got] == [
            (1, "p1", "붙박이장 사진"), (1, "p2", "하프장 사진")]
        assert all(x["customer_name"] == "시험 고객" and x["address"] == "시험 주소" for x in got)


def test_pending_does_not_change_money_or_check_count():
    base, now = calc([_only_numbers()]), calc([_order()])
    for worker in BOTH:
        a, b = person(base, worker), person(now, worker)
        assert (b.construction, b.freight, b.total) == (a.construction, a.freight, a.total)
    assert [ln.units for ln in now.lines.product_lines] == [ln.units for ln in base.lines.product_lines]
    # 확인 필요 카드는 품목당 한 장씩 그대로(사람 수만큼 늘지 않는다).
    assert [(ch.reason, ch.item_ref) for ch in now.lines.checks] == [(REASON_ZERO_UNITS, "p1"), (REASON_ZERO_UNITS, "p2")]
    rows_now, rows_base = _rows(now), _rows(base)
    for worker in BOTH:
        for key in ("construction", "freight", "total", "pay"):
            assert rows_now[worker][key] == rows_base[worker][key]
        assert [d["total"] for d in rows_now[worker]["days"]] == [d["total"] for d in rows_base[worker]["days"]]
        assert rows_now[worker]["checks"] == rows_base[worker]["checks"]


def test_dismissed_item_leaves_pending():
    c = calc([_order()], dismissals=[Dismissal(D, 1, "p1", REASON_ZERO_UNITS, "붙박이장 사진", 0)])
    for worker in BOTH:
        assert [x["item_ref"] for x in _pending(_rows(c), worker)] == ["p2"]
    assert [ch.item_ref for ch in c.lines.checks] == ["p2"]


def test_one_worker_units_removes_only_that_worker():
    c = calc([_order()], overrides=[LineOverride(D, "김일", 1, "p1", units=3)])
    rows = _rows(c)
    assert [x["item_ref"] for x in _pending(rows, "김일")] == ["p2"]
    assert [x["item_ref"] for x in _pending(rows, "이이")] == ["p1", "p2"]
    assert any(ch.item_ref == "p1" for ch in c.lines.checks)   # 이이 몫이 남아 카드도 남는다


def test_day_with_only_pending_still_shows_without_money():
    c = calc([od(1, it("p1", 0, ("김일",), name="붙박이장 사진"))])
    rows = _rows(c)
    days = rows["김일"]["days"]
    assert [x["item_ref"] for d in days for x in d["pending"]] == ["p1"]
    assert days[0]["lines"] == [] and rows["김일"]["construction"] == 0
