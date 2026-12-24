"""완료 탭 AS 방문 줄 — 한 집에 AS 를 두 번 넘게 접수했을 때 줄마다 제 날 · 제 기사 · 제 내용이 나온다.

번호 없는 옛 기록, 지운 기록, 사무실이 완료일만 적어 끝낸 접수까지 본다. 이름 · 번호는 모두 가짜다.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, OrderAttachment, User
from tests.domains.test_completion_unfinished_days import reversed_reads
from tests.support.completion_paths import can_see_visit, load_as_visits

TODAY = datetime.date(2026, 12, 16)  # 최근 30일의 첫날은 2026-11-16
WORKERS = ["시험현재기사", "", "시험현재보조"]
NOW_TEXT = "이번 접수 글\n\n시험 메모"
CYCLES = [{"cycle_id": "cy-0", "assignees": [{"names": ["시험처음기사"]}], "initial_content": "처음 접수 글"},
          {"cycle_id": "cy-1", "assignees": [{"names": ["시험옛기사", "시험옛보조"]}], "initial_content": "둘째 접수 때 글"},
          {"assignees": [{"names": ["시험번호없는기사"]}], "initial_content": "번호 없는 접수 글"},
          {"cycle_id": "cy-2", "assignees": [{"names": ["시험배정기사"]}], "initial_content": "이번 접수 때 글"}]


def _entry(kind: str, eid: str, **extra: Any) -> dict[str, Any]:
    return {"id": eid, "type": kind, "round": 1, "ts": "2026-12-10T03:05:00", **extra}


def _order(log: list[Any], cycles: list[Any] | None = None, status: str = "AS_RECEIVED", **lifecycle: Any) -> Order:
    order = Order(received_date="2026-11-01", customer_name="시험손님나", phone="010-0000-0000", address="서울 어딘가 1",
                  product="시험장", status=status, is_erp_order=True, as_axis_status="received", notes="시험 메모",
                  structured_data={
                      "parties": {"customer": {"name": "시험손님가"}, "manager": {"name": "시험담당"}},
                      "shipment": {"as_log": log, "construction_workers": WORKERS, "as_content": "<p>이번 접수 글</p>"},
                      "as_lifecycle": {"current_cycle_id": "cy-2", "cycles": cycles if cycles is not None else CYCLES,
                                       **lifecycle},
                  })
    db_session.add(order)
    db_session.commit()
    return order


def _photo(order_id: int, log_id: str, name: str, **extra: Any) -> int:
    att = OrderAttachment(order_id=order_id, as_log_id=log_id, filename=f"{name}.jpg", file_type="image/jpeg",
                          storage_key=f"as-{order_id}-{name}.jpg", **{"category": "as", **extra})
    db_session.add(att)
    db_session.commit()
    return att.id


def _visits(order: Order, period: str = "") -> list[dict[str, Any]]:
    admin = db_session.query(User).filter_by(username="twice_admin").first()
    if admin is None:
        admin = User(username="twice_admin", password=generate_password_hash("x"), role="ADMIN", team="CS", name="시험관리")
        db_session.add(admin)
        db_session.commit()
    return load_as_visits(db_session, admin, today=TODAY, period=period, focus_order_id=order.id,
                          view_url=lambda key: f"보기/{key}")


def _row(order: Order, key: str, **cells: Any) -> dict[str, Any]:
    return {"id": f"asv-{order.id}-{key}", "order_id": order.id, "order_no": f"#{order.id}", "customer_name": "시험손님가",
            "manager_name": "시험담당", "photo_count": 0, "photos": [], **cells}


def _shot(order: Order, att_id: int, name: str) -> dict[str, Any]:
    key = f"as-{order.id}-{name}.jpg"
    return {"id": att_id, "view_url": f"보기/{key}", "small_url": f"/api/files/thumb/{key}"}


def test_two_receipts_with_the_same_round_make_two_whole_lines(app) -> None:
    """완료로 끝낸 뒤 다시 접수하면 회차 숫자가 같아도 접수 번호가 달라 줄이 둘이다."""
    with app.app_context():
        order = _order([
            _entry("reception", "r1", cycle_id="cy-1", text="<p>지난 접수 글</p>"),
            _entry("completion", "c1", cycle_id="cy-1", by="시험지난기사", ts="2026-12-02T01:00:00", text="<p>지난 방문 말</p>"),
            _entry("verdict", "v1", cycle_id="cy-1", verdict="resolved", ts="2026-12-02T02:30:00", text="<p>판정 말</p>"),
            _entry("completion", "c2", cycle_id="cy-2", text="<p>이번 방문 말</p>"),
        ])
        first, second = _photo(order.id, "c1", "first"), _photo(order.id, "c2", "second")
        assert _visits(order) == [
            _row(order, "c2", round=1, verdict="done", visit_date="2026-12-10", visit_time="12:05", next_round=None,
                 installer="시험현재기사", installer_note="이번 방문 말", as_content=NOW_TEXT,
                 photo_count=1, photos=[_shot(order, second, "second")]),
            _row(order, "v1", round=1, verdict="resolved", visit_date="2026-12-02", visit_time="11:30", next_round=None,
                 installer="시험지난기사", installer_note="지난 방문 말", as_content="지난 접수 글",
                 photo_count=1, photos=[_shot(order, first, "first")]),
        ]


@pytest.mark.parametrize("verdict_has, done_has", [(None, "cy-1"), ("cy-1", None)])
def test_old_record_without_receipt_number_is_the_same_visit(app, verdict_has, done_has) -> None:
    with app.app_context():
        order = _order([_entry("completion", "c1", cycle_id=done_has, by="시험지난기사"),
                        _entry("verdict", "v1", cycle_id=verdict_has, verdict="resolved")])
        assert [(r["id"], r["installer"]) for r in _visits(order)] == [(f"asv-{order.id}-v1", "시험지난기사")]


@pytest.mark.parametrize("cycle_id, installer, content", [
    ("cy-1", "시험옛기사", "고친 접수 글"), ("cy-0", "시험처음기사", "처음 접수 글"),
    ("cy-2", "시험현재기사", NOW_TEXT), ("cy-없음", "시험현재기사", NOW_TEXT), (None, "시험현재기사", NOW_TEXT),
])
def test_installer_and_content_follow_the_receipt_of_the_record(app, cycle_id, installer, content) -> None:
    with app.app_context():
        order = _order([
            _entry("reception", "r1", cycle_id="cy-1", text="<p>고친 접수 글</p>"),
            _entry("reception", "r2", cycle_id="cy-1", text=""),
            _entry("memo", "m1", cycle_id="cy-1", text="<p>다른 메모</p>"),
            _entry("reception", "r3", cycle_id="cy-2", text="<p>이번 접수 기록</p>"),
            _entry("reception", "r4", text="<p>번호 없는 기록</p>"),
            _entry("verdict", "v1", cycle_id=cycle_id, verdict="resolved"),
        ])
        assert [(r["installer"], r["as_content"]) for r in _visits(order)] == [(installer, content)]


def test_unknown_receipt_number_without_a_receipt_list(app) -> None:
    with app.app_context():
        order = _order([_entry("verdict", "v1", cycle_id="cy-9", verdict="unresolved", round="2")], cycles=None)
        order.structured_data = {**order.structured_data, "as_lifecycle": {"current_cycle_id": "cy-2"}}
        db_session.commit()
        assert [(r["round"], r["next_round"], r["installer"]) for r in _visits(order)] == [(2, 3, "시험현재기사")]


def test_installer_and_words_come_from_that_round_completion(app) -> None:
    """이름은 그 회차 기사 완료 기록에서만 가져오고, 그 기록에 글이 없으면 판정 글을 보여 준다."""
    with app.app_context():
        order = _order([
            _entry("reception", "r1", by="시험접수자"),
            _entry("completion", "other", round=2, by="시험다음회차", ts="2026-12-01T01:00:00"),
            _entry("completion", "blank", by=""),
            _entry("completion", "c1", by="시험지난기사", text=""),
            {"type": "completion", "round": 1, "ts": "2026-12-09T01:00:00"},  # 번호 없이 적힌 기록
            _entry("verdict", "v1", verdict="unresolved", ts="2026-12-12T01:00:00", text="<p>판정 말</p>"),
        ])
        row = _visits(order)[0]
        assert (row["installer"], row["installer_note"]) == ("시험지난기사", "판정 말")
        numbered = _order([_entry("completion", 9, by=7)])  # 번호 · 이름 칸에 숫자가 든 기록
        _photo(numbered.id, "9", "numbered")
        assert [(r["installer"], r["photo_count"]) for r in _visits(numbered)] == [("7", 1)]


def test_deleted_and_broken_records_are_not_read(app) -> None:
    with app.app_context():
        order = _order([
            "글만 든 줄",
            _entry("completion", "gone1", by="시험지운기사", text="<p>지운 말</p>", deleted=True),
            _entry("completion", "c1", by="시험지난기사", text="<p>남은 말</p><script>숨은 글</script>"),
            _entry("completion", "gone2", by="시험지운기사", text="<p>지운 말</p>", deleted=True),
            _entry("verdict", "v1", verdict="resolved", round=0),  # 회차 칸이 0 이거나 숫자가 아니면 첫 회차
            _entry("verdict", "v4", verdict="resolved", round="둘"),
            _entry("verdict", "v2", verdict="hold"),
            _entry("verdict", "v3", verdict="resolved", ts="때를 모름"),
        ])
        _photo(order.id, "gone1", "gone")
        assert [(r["round"], r["installer"], r["installer_note"], r["photo_count"]) for r in _visits(order)] == [
            (1, "시험지난기사", "남은 말", 0)] * 2


def test_customer_name_written_as_plain_text_falls_back_to_the_order(app) -> None:
    with app.app_context():
        order = _order([_entry("verdict", "v1", verdict="resolved")])
        order.structured_data = {**order.structured_data, "parties": {"customer": "시험손님다"}}
        db_session.commit()
        assert [(r["customer_name"], r["manager_name"]) for r in _visits(order)] == [("시험손님나", "")]


def test_visit_on_the_first_day_of_recent_is_not_older(app) -> None:
    with app.app_context():
        order = _order([_entry("verdict", "v1", verdict="resolved", ts="2026-11-16T03:00:00")])
        assert [r["visit_date"] for r in _visits(order, "recent")] == ["2026-11-16"]
        assert _visits(order, "older") == []


def test_nobody_signed_in_sees_no_visit(app) -> None:
    with app.app_context():
        assert can_see_visit(None, _order([]), "시험현재기사") is False


def test_field_worker_sees_a_visit_under_their_name_or_login(app) -> None:
    """이름 앞뒤 빈칸 · 대소문자는 따지지 않고, 로그인 아이디로 적힌 것도 본인 것이다. 영업은 담당 주문을 본다."""
    with app.app_context():
        worker = SimpleNamespace(id=None, role="STAFF", team="CONSTRUCTION", name=" 시험기사 ", username="Kisa",
                                 as_installer=False)
        order = _order([])
        assert [can_see_visit(worker, order, who) for who in ("시험남 ·  시험기사 ", "KISA", "시험남")] == [
            True, True, False]
        worker.name = None
        assert can_see_visit(worker, order, "x") is False
        sales = SimpleNamespace(id=None, role="STAFF", team="SALES", name="시험담당", username="x1", as_installer=False)
        assert can_see_visit(sales, order, "시험남") is True
        sales.name = "시험현재보조"  # 시공자 칸에 든 것만으로는 영업 담당이 아니다
        assert can_see_visit(sales, order, "시험남") is False


def test_receipt_date_line_of_an_order_without_shipment(app) -> None:
    with app.app_context():
        order = _order([])
        order.structured_data = {"parties": {}, "as_lifecycle": {"cycles": [_done("cy-1", "2026-12-01", "2026-12-09")]}}
        db_session.commit()
        assert [(r["visit_date"], r["installer"]) for r in _visits(order)] == [("2026-12-09", "")]


def _done(cycle_id: str | None, received: str, completed: str) -> dict[str, Any]:
    return {"cycle_id": cycle_id, "transitions": [{"to": "COMPLETED"}], "received_date": received, "completed_date": completed,
            "initial_content": f"{completed} 접수 글"}


@pytest.mark.parametrize("status, shown", [("AS_COMPLETED", ["2026-12-03"]), ("AS_RECEIVED", ["2026-12-09", "2026-12-03"])])
def test_receipts_closed_by_date_only(app, status, shown) -> None:
    """지금 AS 완료인 주문은 마지막 접수를 빼고(주문 줄이 이미 보인다), 그 밖에는 다 줄이 된다.

    완료로 넘기지 않은 접수와 완료일 자리에 날짜가 아닌 글이 든 접수는 줄이 아니다. 시각 · 숫자로 적힌 날도 그날이다.
    """
    with app.app_context():
        order = _order([], cycles=[_done("cy-0", "2026-12-01", "2026-12-03T15:00:00"),
                                   {**_done("cy-a", "2026-12-04", "2026-12-07"), "transitions": []},
                                   _done("cy-b", "2026-12-04", "미정"), _done("cy-1", "2026-12-05", 20261209)],
                       status=status)
        assert [r["visit_date"] for r in _visits(order)] == shown


def test_line_made_from_the_completion_date(app) -> None:
    """회차는 그날까지(그날 포함)의 미결 수 + 1 — 뒤에 난 미결 · 완결 판정은 빼고, 때를 못 읽는 미결은 센다."""
    with app.app_context():
        order = _order([
            _entry("verdict", "old", cycle_id="cy-x", verdict="resolved", ts="2026-11-20T03:00:00"),
            _entry("verdict", "u1", cycle_id="cy-x", verdict="unresolved", ts="2026-12-09T03:00:00"),
            _entry("verdict", "u2", cycle_id="cy-x", verdict="unresolved", ts="2026-12-12T03:00:00", round=2),
            _entry("verdict", "u3", cycle_id="cy-x", verdict="unresolved", ts="때를 모름"),
        ], cycles=[{**_done("cy-1", "2026-12-01", "2026-12-09"), "assignees": [{"names": ["시험옛기사", "시험옛보조"]}]}])
        assert [r for r in _visits(order) if r["verdict"] == "done"] == [_row(
            order, "cycle-cy-1", round=3, verdict="done", visit_date="2026-12-09", visit_time="", next_round=None,
            installer="시험옛기사 · 시험옛보조", installer_note="", as_content="2026-12-09 접수 글")]


@pytest.mark.parametrize("record_cycle, day, lines", [
    ("cy-1", "2026-11-28", 1),  # 같은 접수의 완결 판정이 이미 줄이다(날짜가 벗어나도)
    ("cy-x", "2026-12-05", 2),  # 다른 접수의 판정은 날짜가 겹쳐도 남의 것
    (None, "2026-12-01", 1),    # 번호 없는 기록은 접수한 날부터
    (None, "2026-12-09", 1),    # 끝낸 날까지를 같은 접수로 본다
    (None, "2026-11-30", 2),
    ("cy-1", "모름", 1),        # 때를 못 읽는 판정은 줄이 없어 완료일 줄이 선다
])
def test_completion_date_line_is_not_doubled(app, record_cycle, day, lines) -> None:
    with app.app_context():
        order = _order([_entry("verdict", "v1", cycle_id=record_cycle, verdict="resolved", ts=f"{day}T03:00:00")],
                       cycles=[_done("cy-1", "2026-12-01", "2026-12-09")])
        assert len(_visits(order)) == lines


def test_past_receipt_closed_by_date_names_its_last_installer(app) -> None:
    """적어 둔 배정이 있으면 마지막 기사, 없으면 다음 접수 때 남긴 시공자 칸의 이름이다."""
    with app.app_context():
        order = _order([], cycles=[
            "글만 든 줄", _done("cy-0", "2026-12-01", "2026-12-03"),
            {**_done("cy-1", "2026-12-04", "2026-12-07"),
             "assignees": [{"names": ["시험먼저기사"]}, {"names": ["시험마지막기사"]}],
             "pre_register": {"construction_workers": {"before": ["시험앞기사"]}}},
        ])
        assert [r["installer"] for r in _visits(order)] == ["시험마지막기사", "시험앞기사"]


def test_each_receipt_and_round_keeps_its_own_line_words_and_photos(app) -> None:
    with app.app_context():
        order = _order([_entry("completion", "c1", cycle_id="cy-1", ts="2026-12-02T01:00:00"),
                        _entry("completion", "c2", cycle_id="cy-2", ts="2026-12-03T01:00:00", text="첫 방문 말"),
                        _entry("completion", "c3", cycle_id="cy-2", round=2, ts="2026-12-04T01:00:00", text="둘째 말")])
        first, second, third = [_photo(order.id, name, name) for name in ("c1", "c2", "c3")]
        _photo(order.id, "c1", "not-as", category="construction")  # AS 사진이 아닌 것은 싣지 않는다
        again = _photo(order.id, "c1", "c1-again")
        with reversed_reads():  # 한 방문의 사진은 올린 순서로 나온다
            assert [(r["id"], r["installer_note"], [p["id"] for p in r["photos"]]) for r in _visits(order)] == [
                (f"asv-{order.id}-c3", "둘째 말", [third]), (f"asv-{order.id}-c2", "첫 방문 말", [second]),
                (f"asv-{order.id}-c1", "", [first, again])]


def test_bare_document_still_makes_whole_lines(app) -> None:
    """손님 · 시공자 · 기록 칸이 없고 기사 번호가 숫자로 적힌 주문도 줄이 된다. AS 글이 없으면 메모만 나온다."""
    with app.app_context():
        order = _order([])
        order.structured_data = {"shipment": {"as_log": [{"type": "verdict", "verdict": "resolved",
                                                          "ts": "2026-12-10T03:05:00"}]}}
        order.customer_name, order.notes = "", None
        db_session.commit()
        rows = _visits(order)
        assert [(r["id"], r["installer"], r["customer_name"], r["manager_name"], r["as_content"]) for r in rows] == [
            (f"asv-{order.id}-2026-12-10", "", "", "", "")]
        order.notes = " 시험 메모 \n"
        db_session.commit()
        assert [r["as_content"] for r in _visits(order)] == ["시험 메모"]
        order.structured_data = {"shipment": {"construction_workers": ["", 7]}, "parties": {"customer": {"name": 3}},
                                 "as_lifecycle": {"cycles": [_done(None, "2026-12-01", "2026-12-09")]}}
        db_session.commit()
        assert [(r["id"], r["installer"], r["customer_name"]) for r in _visits(order)] == [(f"asv-{order.id}-cycle-0", "7", "3")]
        admin = db_session.query(User).filter_by(username="twice_admin").one()
        for word in ({}, {"query_text": None}):  # 찾는 말을 안 넘겨도 다 나온다
            assert len(load_as_visits(db_session, admin, today=TODAY, **word)) == 1
