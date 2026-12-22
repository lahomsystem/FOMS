"""완료 탭 — 재시공을 접수하고 끝난 날도 그날 줄과 사진으로 보인다(2026-12-22 사장님 "완료탭 당일에 다 보여 줘야 돼").

접수는 진짜 API 로 한다(방문 줄의 닫은 시각이 비는 것까지 그대로). 이름 · 주소는 모두 가짜다.
"""
from __future__ import annotations

import copy
import datetime

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.cs import completion_work_days as wd
from foms.services.cs.completion_remake_days import remake_days
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.orders import remake_state as rs
from models import Order, OrderConstructionAttempt
from tests.domains.test_completion_work_day_rows import (  # noqa: F401 - visit_history 는 시험 준비물
    UID_A, UID_B, _admin, _att, _scope, visit_history,
)

NAMES = ("가짜 붙박이장", "가짜 신발장", "가짜 화장대")


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _house(day: str, *, started: bool = True) -> tuple[Order, list[int]]:
    order = Order(received_date="2026-11-20", customer_name="재시공집", phone="010-0000-0000", address="가짜시", product="가짜장",
                  status="CONSTRUCTION", erp_stage_code="CONSTRUCTION", is_erp_order=True,
                  structured_data={"workflow": {"stage": "CONSTRUCTION"}, "schedule": {"construction": {"date": day}},
                                   "shipment": {"construction_workers": ["가짜기사", "가짜둘째"]},
                                   "parties": {"customer": {"name": "재시공집"}},
                                   "items": [{"product_name": n, "quantity": 1} for n in NAMES]})
    db_session.add(order)
    db_session.flush()
    ids = [_att(db_session, order.id, f"day{i}", created=now_utc_naive()).id for i in range(2)]
    if started:
        evidence = {"before": [ids[0]], "after": [ids[1]]}
        db_session.add(OrderConstructionAttempt(order_id=order.id, status="IN_PROGRESS", is_current=True,
                                                started_at=now_utc_naive(), evidence=evidence))
        order.structured_data["construction"] = {"evidence": evidence}
        flag_modified(order, "structured_data")
    db_session.commit()
    return order, ids


def _register(client, name: str, order: Order, refs: list[str], **extra) -> None:
    user = _admin(db_session, name)
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    resp = client.post(f"/api/orders/{order.id}/remake", json={"item_refs": refs, "reason": "make", **extra})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _rows(order_id: int, period: str = "recent") -> list[dict]:
    db_session.expire_all()
    return [r for r in wd.load_work_days(db_session, _scope(db_session), today=get_today_kst(), period=period)
            if r["order_id"] == order_id]


@pytest.mark.parametrize("period", ["recent", ""])
def test_two_of_three_done_then_remake_shows_that_day_once_with_all_photos(client, period) -> None:
    today = get_today_kst().isoformat()
    order, ids = _house(today)
    oid = order.id
    flaw = _att(db_session, oid, "flaw").id
    db_session.commit()
    _register(client, f"rd-two{period}", order, ["idx:0"], photo_ids=[flaw, ids[1]])
    attempt = db_session.query(OrderConstructionAttempt).filter_by(order_id=oid).one()
    assert attempt.status == "VISITED" and attempt.completed_at is None  # 이 칸이 비어 예전에는 줄이 빠졌다
    rows = _rows(oid, period)
    assert [(r["kind"], r["visit_date"], r["note"], r["installer"]) for r in rows] == [
        ("partial", today, "가짜 신발장, 가짜 화장대", "가짜기사 · 가짜둘째")]
    assert [p["id"] for p in rows[0]["photos"]] == [*ids, flaw]
    assert rows[0]["id"].startswith("wd-") and _rows(oid, "older") == []


def test_nothing_installed_and_no_started_visit_is_a_failed_day(client) -> None:
    today = get_today_kst().isoformat()
    order, ids = _house(today, started=False)
    _register(client, "rd-none", order, ["idx:0", "idx:1", "idx:2"], rest_installed=False)
    rows = _rows(order.id)
    assert [(r["kind"], r["visit_date"], r["note"]) for r in rows] == [("fail", today, "재시공 접수 · 제작 잘못")]
    assert [p["id"] for p in rows[0]["photos"]] == ids


def test_day_is_the_visit_day_and_cancelled_receipt_has_no_row(client) -> None:
    yesterday = (get_today_kst() - datetime.timedelta(days=1)).isoformat()
    order, _ids = _house(yesterday)
    oid = order.id
    _register(client, "rd-late", order, ["idx:0"])
    assert [r["visit_date"] for r in _rows(oid)] == [yesterday]  # 다음 날 접수해도 다녀온 날 줄이다
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["remake"]["cycles"][0]["status"] = rs.CANCELLED
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    assert _rows(oid) == []


def test_worker_filter_finds_either_installer(client) -> None:
    order, _ids = _house(get_today_kst().isoformat())
    oid = order.id
    _register(client, "rd-filter", order, ["idx:0"])
    for worker, count in (("가짜둘째", 1), ("없는사람", 0)):
        body = client.get("/api/orders/completion", query_string={"worker": worker}).get_json()
        assert len([r for r in body["work_days"] if r["order_id"] == oid]) == count


def test_second_receipt_uses_the_revisit_day_and_counts_only_revisit_items() -> None:
    a, b = {"uid": UID_A, "index": 0, "name": "붙박이장"}, {"uid": None, "index": 1, "name": "신발장"}  # 신발장은 접수 뒤에 번호가 붙었다
    first = {"cycle_id": "1", "status": "CLOSED", "opened_at": "2026-12-01T05:00:00", "items": [a, b], "reason": "drawing",
             "rest_installed": True, "first_installers": {"workers": ["가"], "day": "2026-12-01"}, "visit": {"date": "2026-12-05"}}
    again = {**first, "cycle_id": "2", "opened_at": "2026-12-05T05:00:00", "items": [a], "first_installers": {"workers": ["나"], "day": "2026-12-01"}}
    sd = {"items": [{"uid": UID_A, "product_name": "붙박이장"}, {"uid": UID_B, "product_name": "신발장"}, {"product_name": "화장대"}],
          "remake": {"cycles": [first, again, {**again, "cycle_id": "3", "items": [a]}]}}
    days = remake_days(sd)
    assert "redone" not in {d["kind"] for d in days}  # 닫은 시각이 없는 건은 끝낸 날 줄이 없다
    assert [(d["day"], d["kind"], d["installer"], d["note"]) for d in days][:2] == [
        ("2026-12-01", "partial", "가", "화장대"), ("2026-12-05", "partial", "나", "신발장")]
    assert days[2]["kind"] == "fail"  # 다시 달러 간 장을 그대로 다시 만들면 끝낸 제품이 없는 날이다


def _finish_revisit(oid: int, names: list[str]) -> list[int]:
    """재방문 [시공 완료]까지 — 새 방문 줄에 봉인하고 진짜 갈고리(``close_on_complete``)로 건을 닫는다."""
    from foms.services.orders.remake_service import close_on_complete
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["remake"]["cycles"][0]["visit"] = {"date": get_today_kst().isoformat(), "time": "", "workers": names}
    sd["shipment"]["construction_workers"] = names
    order.structured_data = sd
    flag_modified(order, "structured_data")
    ids = [_att(db_session, oid, f"re{i}", created=now_utc_naive()).id for i in range(3)]
    db_session.add(OrderConstructionAttempt(order_id=oid, status="COMPLETED", completed_at=now_utc_naive(), completed_by=names[0],
                                            evidence={"before": [ids[0]], "after": ids[1:]}))
    assert close_on_complete(order, actor_user_id=None) is True
    order.status = "COMPLETED"
    db_session.commit()
    return ids


def test_finished_revisit_has_its_own_row_and_its_installer_keeps_it_after_as(client, visit_history) -> None:
    """재시공을 끝낸 날도 한 줄(그날 사진만). 뒤에 AS 가 다른 기사에게 넘어가도 끝낸 기사 폰에 남는다."""
    from werkzeug.security import generate_password_hash
    from models import User
    today = get_today_kst().isoformat()
    first_day = (get_today_kst() - datetime.timedelta(days=4)).isoformat()
    order, first_ids = _house(first_day)
    oid = order.id
    _register(client, "rd-again", order, ["idx:0"])
    again = _finish_revisit(oid, ["가짜재방문"])
    by_day = {r["visit_date"]: r for r in _rows(oid)}
    assert sorted(by_day) == [first_day, today]
    assert (by_day[today]["kind"], by_day[today]["installer"], by_day[today]["note"]) == ("redone", "가짜재방문", NAMES[0])
    assert [p["id"] for p in by_day[today]["photos"]] == again and [p["id"] for p in by_day[first_day]["photos"]] == first_ids

    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["construction_workers"] = ["가짜AS기사"]
    order.structured_data, order.status = sd, "AS_RECEIVED"
    db_session.commit()
    for name, days in (("가짜재방문", [today]), ("가짜기사", [today, first_day]), ("상관없는기사", [])):
        user = User(username=f"rd-{name}", password=generate_password_hash("x"), role="STAFF", team="CONSTRUCTION", name=name)
        db_session.add(user)
        db_session.commit()
        with client.session_transaction() as sess:
            sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
        body = client.get("/api/orders/completion").get_json()
        assert body["data"]["view"] == "field"
        assert [r["visit_date"] for r in body["work_days"] if r["order_id"] == oid] == days, name
