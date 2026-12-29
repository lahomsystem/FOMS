"""완료 화면에 띄울 재시공 날 — 한 집에 재시공을 두 번 접수했을 때와 기록이 덜 찬 때.

앞의 시험은 재시공 기록(``remake.cycles``)만 읽는 셈이라 주문 문서를 손으로 지어 바로 부르고, 뒤의 시험은 그 기록이
'미완료로 다녀온 날' 줄과 사진이 되는 것을 본다. 이름 · 제품은 모두 가짜다.
"""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from models import Order
from tests.domains.test_completion_unfinished_days import T, _attempt, _days, _order, _visit
from tests.domains.test_completion_work_day_rows import UID_B, _att, visit_history
from tests.support.completion_paths import remake_days

__all__ = ["visit_history"]

UID_DESK = "33333333-3333-4333-8333-333333333333"
ITEMS = [{"product_name": "시험 붙박이장"}, {"uid": UID_DESK, "product_name": "시험 화장대"}, {"product_name": "시험 신발장"}]
STEPS = ["메모만 적힌 줄", {"command": "REMAKE_SCHEDULE", "payload": {"attempt_id": 77}},
         {"command": "REMAKE_REGISTER", "payload": {"attempt_id": 42}}]


def _sd(*cycles: Any, construction: str = "2026-12-02") -> dict[str, Any]:
    return {"items": ITEMS, "schedule": {"construction": {"date": construction}}, "remake": {"cycles": list(cycles)}}


def _cycle(**extra: Any) -> dict[str, Any]:
    base = {"cycle_id": "cy-1", "no": 1, "status": "RECEIVED", "opened_at": "2026-12-05T01:00:00",
            "items": [{"uid": UID_DESK, "name": "시험 화장대"}]}
    return {**base, **extra}


def _first(closed_at: str) -> dict[str, Any]:
    return _cycle(status="CLOSED", opened_at="2026-12-03T01:00:00", reason="make", rest_installed=True,
                  first_installers={"day": "2026-12-02", "workers": ["시험기사갑", "", "시험기사을"]},
                  opened_by="시험접수갑", transitions=STEPS, photo_ids=[11, "12", 13],
                  visit={"date": "2026-12-08", "workers": ["시험재방문갑", "", "시험재방문을"]}, closed_at=closed_at)


FIRST_ROW = {"key": "rcy-1", "clock": "10:00", "day": "2026-12-02", "kind": "partial",
             "installer": "시험기사갑 · 시험기사을", "note": "시험 붙박이장, 시험 신발장", "attempt_id": "42",
             "photo_ids": [11, 13], "remaining": "시험 화장대"}


def _second() -> dict[str, Any]:
    return _cycle(cycle_id=None, no=2, opened_at="2026-12-10T08:00:00", reason="unknown", first_installers=None,
                  opened_by="시험접수을")


SECOND_ROW = {"key": "r2", "clock": "17:00", "day": "2026-12-08", "kind": "fail", "installer": "시험접수을",
              "note": "재시공 접수", "attempt_id": "", "photo_ids": []}


def test_redone_day_disappears_when_remade_again_for_that_day() -> None:
    """끝낸 날과 다음 접수의 다녀온 날이 같으면 끝낸 날 줄은 없다."""
    assert remake_days(_sd(_first("2026-12-08T05:00:00"), _second())) == [FIRST_ROW, SECOND_ROW]


def test_redone_day_stays_when_it_closed_before_the_visit_date() -> None:
    """재방문 날보다 먼저 닫았으면 끝낸 날은 닫은 날이고, 다음 접수 줄과 따로 남는다."""
    redone = {"key": "dcy-1", "clock": "14:00", "day": "2026-12-07", "kind": "redone",
              "installer": "시험재방문갑 · 시험재방문을", "note": "시험 화장대", "attempt_id": "",
              "closed_at": "2026-12-07T05:00:00", "photo_ids": []}
    assert remake_days(_sd(_first("2026-12-07T05:00:00"), _second())) == [FIRST_ROW, redone, SECOND_ROW]


@pytest.mark.parametrize("first_day, construction, expected", [
    ("", "2026-12-20", "2026-12-05"),            # 적힌 날이 없고 시공일은 접수 뒤 → 접수한 날
    (20261201, "2026-12-04", "2026-12-04"),      # 날짜 칸에 숫자가 든 기록
    ("2026-12-04T09:00", "2026-12-01", "2026-12-04"),
    ("2026-12-05", "2026-12-01", "2026-12-05"),  # 접수한 날 다녀온 것
])
def test_visited_day(first_day: Any, construction: str, expected: str) -> None:
    cycle = _cycle(first_installers={"day": first_day})
    assert [r["day"] for r in remake_days(_sd(cycle, construction=construction))] == [expected]


@pytest.mark.parametrize("reason, rest, items, kind, note", [
    ("drawing", False, [{"uid": UID_DESK}], "fail", "재시공 접수 · 도면 잘못"),
    ("measure", True, [{"uid": UID_DESK}, {"index": 0}, {"index": 2}], "fail", "재시공 접수 · 실측 잘못"),
    ("measure", True, None, "partial", "시험 붙박이장, 시험 화장대, 시험 신발장"),
    (None, True, [{"index": 0}], "partial", "시험 화장대, 시험 신발장"),
])
def test_partial_only_when_something_else_was_installed(reason, rest, items, kind, note) -> None:
    cycle = _cycle(reason=reason, rest_installed=rest, items=items)
    assert [(r["kind"], r["note"]) for r in remake_days(_sd(cycle))] == [(kind, note)]


def test_broken_and_cancelled_records_make_no_row() -> None:
    sd = _sd("글만 든 줄", _cycle(status="CANCELLED"), _cycle(opened_at=""))
    assert remake_days(sd) == []
    assert remake_days({}) == []
    assert remake_days({"remake": {}}) == []


def test_open_record_with_close_time_is_not_a_redone_day() -> None:
    """닫은 시각 · 재방문 날이 적혀 있어도 아직 열린 건이면 끝낸 날 줄이 없다."""
    cycle = _cycle(closed_at="2026-12-09T05:00:00", visit={"date": "2026-12-09"}, first_installers={"workers": None},
                   opened_by="시험접수갑")
    assert [(r["key"], r["installer"]) for r in remake_days(_sd(cycle))] == [("rcy-1", "시험접수갑")]


def test_redone_day_of_a_record_with_only_its_number_and_broken_items() -> None:
    cycle = _cycle(cycle_id=None, no=3, status="CLOSED", closed_at="2026-12-08T05:00:00", opened_by=7,
                   visit={"date": "2026-12-08", "workers": [8]},
                   items=[{"uid": UID_DESK, "name": "시험 화장대"}, "깨진 칸", {"index": 2, "name": 7}, {"uid": "이름 없는 줄"}])
    assert [(r["key"], r["installer"], r["note"]) for r in remake_days(_sd(cycle))] == [
        ("r3", "7", "재시공 접수"), ("d3", "8", "시험 화장대, 7, ")]


def test_sparse_or_oddly_typed_record_still_makes_its_rows() -> None:
    """방문 줄 번호를 못 남겼거나, 이름 · 사유 칸에 글이 아닌 값이 들었어도 줄은 선다."""
    first = _cycle(reason=["make"], first_installers={"workers": [7]},
                   items=["깨진 칸", {"index": 0, "name": "시험 붙박이장"}, {"uid": UID_DESK, "name": 5}],
                   transitions=[{"command": "REMAKE_REGISTER", "payload": {}}])
    second = _cycle(cycle_id="cy-2", opened_at="2026-12-10T08:00:00", rest_installed=True, items=[{"index": 0}])
    rows = remake_days(_sd(first, second))
    assert [(r["installer"], r["note"], r["attempt_id"]) for r in rows] == [("7", "재시공 접수", ""), ("", "5", "")]


def test_redone_day_without_workers_or_sheet_list() -> None:
    cycle = _cycle(status="CLOSED", closed_at="2026-12-08T05:00:00", visit={"date": "2026-12-08"}, items=None)
    assert [(r["key"], r["installer"], r["note"]) for r in remake_days(_sd(cycle))] == [
        ("rcy-1", "", "재시공 접수"), ("dcy-1", "", "")]


def test_second_remake_names_come_from_the_first_remake_sheets() -> None:
    """두 번째 접수의 '설치한 제품'은 앞 건에서 다시 달러 간 장 — 이름 없는 장은 빈 칸, 장 목록이 없으면 그런 줄도 없다."""
    first = _cycle(items=[{"uid": UID_DESK}, {"uid": "다른 장", "name": "시험 장"}])
    second = _cycle(cycle_id="cy-2", opened_at="2026-12-10T08:00:00", rest_installed=True, items=[])
    assert [(r["kind"], r["note"]) for r in remake_days(_sd(first, second))][-1] == ("partial", ", 시험 장")
    assert [(r["kind"], r["note"]) for r in remake_days(_sd(_cycle(items=None), second))][-1] == ("fail", "재시공 접수")


def test_closed_without_a_visit_date_makes_no_redone_day() -> None:
    cycle = _cycle(status="CLOSED", closed_at="2026-12-09T05:00:00", visit={})
    assert [(r["key"], r["installer"]) for r in remake_days(_sd(cycle))] == [("rcy-1", "")]  # 적힌 사람도 없다


def test_product_not_yet_due_is_left_out_of_the_first_visit() -> None:
    """접수한 날보다 뒤에 시공할 제품은 아직 못 다녀온 것이라 '설치한 제품'에 넣지 않는다."""
    sd = _sd(_cycle(rest_installed=True))
    sd["items"] = [*ITEMS, {"product_name": "시험 뒤날장", "construction_date": "2026-12-20"},
                   {"product_name": "시험 이틀장", "construction_date": "2026-12-02,2026-12-20"}]  # 첫날은 다녀왔다
    assert [r["note"] for r in remake_days(sd)] == ["시험 붙박이장, 시험 신발장, 시험 이틀장"]


def test_remake_day_replaces_its_partial_row(app, visit_history) -> None:
    """재시공 접수 줄은 그 방문의 사진에 접수 사진을 겹치지 않게 더하고, 같은 방문을 '일부' 줄로 또 만들지 않는다."""
    with app.app_context():
        order, neighbor = _order(), _order(name="시험손님다")
        sealed, extra = _att(db_session, order.id, "sealed.jpg"), _att(db_session, order.id, "extra.jpg")
        foreign = _att(db_session, neighbor.id, "foreign.jpg")
        _visit(neighbor, T(2026, 12, 1, 3, 0))
        visit = _visit(order, T(2026, 12, 2, 3, 0), "2026-12-02", after=[sealed.id])
        done = [_attempt(order, "COMPLETED", completed_at=at, evidence={"after": [_att(db_session, order.id, name).id]})
                for name, at in (("far.jpg", T(2026, 12, 9, 1, 0)), ("near.jpg", T(2026, 12, 9, 6, 0)))]
        _attempt(order, "REWORKED", completed_at=T(2026, 12, 9, 5, 0), evidence={})  # 더 가까워도 완료 줄이 아니다
        _attempt(order, "COMPLETED", evidence={})  # 닫은 때가 없는 완료 줄
        cycle = {"cycle_id": "cy-1", "no": 1, "status": "CLOSED", "opened_at": "2026-12-05T01:00:00",
                 "reason": "make", "items": [{"uid": UID_B, "name": "시험 화장대"}], "closed_at": "2026-12-09T05:00:00",
                 "first_installers": {"day": "2026-12-02", "workers": ["시험기사가"]},
                 "visit": {"date": "2026-12-09", "workers": ["시험기사나"]},
                 "photo_ids": [extra.id, sealed.id, extra.id, foreign.id],
                 "transitions": [{"command": "REMAKE_REGISTER", "payload": {"attempt_id": visit.id}}]}
        order.structured_data = {**order.structured_data, "remake": {"cycles": [cycle]}}
        db_session.commit()
        rows = _days(focus_order_id=order.id)
        assert [[p["id"] for p in r["photos"]] for r in rows] == [done[1].evidence["after"], [sealed.id, extra.id]]
        assert [(r["id"], r["kind"], r["visit_date"]) for r in rows] == [
            (f"wd-{order.id}-dcy-1", "redone", "2026-12-09"), (f"wd-{order.id}-rcy-1", "fail", "2026-12-02")]
        assert _days("older", focus_order_id=order.id) == []
        everyone = _days()  # 옆집 줄이 함께 있어도 옆집 사진이 이 집 줄에 붙지 않는다
        assert foreign.id not in {p["id"] for r in everyone if r["order_id"] == order.id for p in r["photos"]}


def _redone(order: Order, closed_at: str) -> None:
    cycle = {"cycle_id": "cy-1", "no": 1, "status": "CLOSED", "opened_at": "2026-12-05T01:00:00", "closed_at": closed_at,
             "reason": "make", "items": [],
             "visit": {"date": "2026-12-09", "workers": ["시험기사나"]}}
    order.structured_data = {**order.structured_data, "remake": {"cycles": [cycle]}}
    db_session.commit()


def test_row_filter_applies_to_remade_orders_too(app, visit_history) -> None:
    with app.app_context():
        first, second = _order(), _order(name="시험손님다")
        _redone(first, "2026-12-09T05:00:00")
        _redone(second, "2026-12-09T05:00:00")
        assert {r["order_id"] for r in _days(keep=lambda o: o.id == first.id)} == {first.id}


def test_remake_pointing_at_another_orders_visit_takes_its_own_loose_photos(app, visit_history) -> None:
    """접수 기록이 남의 방문 줄을 가리키는 깨진 자료라도 그 집 사진만 본다."""
    with app.app_context():
        order, neighbor = _order(), _order(name="시험손님다")
        loose = _att(db_session, order.id, "loose.jpg", created=T(2026, 12, 2, 1, 0))
        theirs = _att(db_session, neighbor.id, "theirs.jpg")
        other = _attempt(neighbor, "COMPLETED", completed_at=T(2026, 12, 2, 1, 0), evidence={"after": [theirs.id]})
        cycle = {"cycle_id": "cy-1", "no": 1, "status": "RECEIVED", "opened_at": "2026-12-02T01:00:00", "items": [],
                 "transitions": [{"command": "REMAKE_REGISTER", "payload": {"attempt_id": other.id}}]}
        order.structured_data = {**order.structured_data, "remake": {"cycles": [cycle]}}
        db_session.commit()
        assert [[p["id"] for p in r["photos"]] for r in _days()] == [[loose.id]]


def test_completion_a_whole_day_away_does_not_close_the_remake(app, visit_history) -> None:
    with app.app_context():
        order = _order()
        sealed = _att(db_session, order.id, "sealed.jpg", created=T(2026, 12, 1, 1, 0))
        loose = _att(db_session, order.id, "loose.jpg", created=T(2026, 12, 9, 1, 0))
        _attempt(order, "COMPLETED", completed_at=T(2026, 12, 10, 5, 0), evidence={"after": [sealed.id]})
        neighbor = _order(name="시험손님다")  # 남의 집 완료 줄은 닫은 때가 꼭 맞아도 쓰지 않는다
        theirs = _att(db_session, neighbor.id, "theirs.jpg")
        _visit(neighbor, T(2026, 12, 1, 3, 0))
        _attempt(neighbor, "COMPLETED", completed_at=T(2026, 12, 9, 5, 0), evidence={"after": [theirs.id]})
        _redone(order, "2026-12-09T05:00:00")
        assert [p["id"] for r in _days() if r["kind"] == "redone" for p in r["photos"]] == [loose.id]
