"""주문 찾기 주소 셋을 나눈 새 코드가 옛 코드와 같은 답 · 같은 SQL 차례 · 같은 기록을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import inspect
import itertools
import logging
import zoneinfo
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask, make_response
from sqlalchemy import event

from foms.api.orders import calendar as old_calendar
from foms.api.orders import nearby as old_nearby
from foms.api.orders import open_for_customer as old_open
from foms.areas.order_lookup.routes import api as new_api
from foms.areas.order_lookup.service import calendar as new_calendar
from foms.areas.order_lookup.service import nearby as new_nearby
from foms.areas.order_lookup.service import open_for_customer as new_open
from models import Order, OrderScheduleDate
from tests.postgres._helpers import pg_session
from tests.postgres.conftest import _pg_module_data_reset, pg_admin_url, pg_engine, pg_test_database

__all__ = ["_pg_module_data_reset", "pg_admin_url", "pg_engine", "pg_test_database"]

FIRST, LAST = 920_001, 920_999
_ids = itertools.count(FIRST)
OLD = {"/api/orders": old_calendar.calendar_orders_response,
       "/api/orders/nearby": old_nearby.nearby_orders_response,
       "/api/orders/open-for-customer": old_open.open_orders_for_customer_response}
NEW = {"/api/orders": inspect.unwrap(new_api.api_orders),
       "/api/orders/nearby": inspect.unwrap(new_api.api_orders_nearby),
       "/api/orders/open-for-customer": inspect.unwrap(new_api.api_open_orders_for_customer)}


def seed(db: Any, **values: Any) -> int:
    number = next(_ids)
    dates = values.pop("dates", [])
    base = {"received_date": "2026-03-01", "customer_name": "손님", "phone": "010-1111-2222",
            "address": "경기 수원시 팔달로 12 101동 202호", "product": "장", "status": "RECEIVED"}
    db.add(Order(id=number, **{**base, **values}))
    db.flush()
    db.add_all(OrderScheduleDate(order_id=number, kind=kind, date=date, source="legacy_column") for kind, date in dates)
    db.commit()
    return number


@pytest.fixture
def db(pg_engine: Any) -> Iterator[Any]:
    session = pg_session(pg_engine)
    yield session
    session.rollback()
    session.query(OrderScheduleDate).filter(OrderScheduleDate.order_id.between(FIRST, LAST)).delete()
    session.query(Order).filter(Order.id.between(FIRST, LAST)).delete()
    session.commit()
    session.close()


class Converter:
    """바깥 주소 서비스 대신 정해 둔 값을 준다. ``broken`` 이면 좌표를 못 찾는다."""

    broken = False

    def analyze_address(self, address: str) -> tuple[Any, Any, None, None]:
        if self.broken or "없는" in address:
            return None, None, None, None
        return 37.5 + len(address) / 1000, 127.0, None, None

    def calculate_route(self, *point: float, timeout: float | None = None) -> dict[str, Any]:
        return {"status": "success", "distance": 1.5, "duration": 7, "timeout": timeout}


#: 옛 코드가 말없이 삼키던 오류를 새 코드가 적는 글. 견줄 때는 새 코드에서 이 줄만 뺀다.
NO_ZONE = "한국 시간대를 읽지 못해 UTC 로 내일 날짜를 셌다"


@pytest.fixture
def same(app: Flask, pg_engine: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Callable[..., Any]:
    """같은 요청을 옛 코드와 새 코드에 보내 답 · SQL · 기록 · 예외가 같은지 보고 새 코드의 것을 돌려준다."""
    for module in (old_nearby, new_nearby):
        monkeypatch.setattr(module, "FOMSAddressConverter", Converter)

    def run(path: str, **query: Any) -> tuple[Any, int, list[str]]:
        seen = []
        for code, modules in ((OLD[path], (old_calendar, old_nearby, old_open)),
                              (NEW[path], (new_calendar, new_nearby, new_open))):
            session = pg_session(pg_engine)
            for module in modules:
                monkeypatch.setattr(module, "get_db", lambda session=session: session)
            sql: list[str] = []

            def note(_c: Any, _cur: Any, statement: str, values: Any, _ctx: Any, _many: bool, sql: list[str] = sql) -> None:
                sql.append(f"{statement} {values!r}")

            event.listen(pg_engine, "after_cursor_execute", note)
            caplog.clear()
            try:
                with app.test_request_context(path, query_string=query), caplog.at_level(logging.WARNING):
                    response = make_response(code())
                    answer: Any = (response.get_data(as_text=True), response.status_code)
            except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
                answer = (type(error).__name__, str(error))
            finally:
                event.remove(pg_engine, "after_cursor_execute", note)
                session.close()
            logs = [f"{r.levelname} {r.getMessage()} {bool(r.exc_info)}" for r in caplog.records]
            seen.append((answer, sql, logs))
        answer, sql, logs = seen[1]
        assert (answer, sql, [line for line in logs if NO_ZONE not in line]) == seen[0]
        if isinstance(answer[1], int):
            return app.json.loads(answer[0]), answer[1], logs
        return answer, answer[1], logs

    return run


def calendar_seed(db: Any) -> dict[str, int]:
    full = {"parties": {"customer": {"name": "새 이름", "phone": "010-9999-8888"}}, "site": {"address_full": "서울 새 주소"},
            "items": [{"product_name": "붙박이장"}, {"name": "신발장"}],
            "schedule": {"measurement": {"date": "2026-03-05", "time": "오전"}, "construction": {"date": "2026-03-20"}}}
    return {
        "erp": seed(db, is_erp_order=True, status="MEASURED", structured_data=full, dates=[("construction", "2026-03-20")]),
        "one_item": seed(db, is_erp_order=True, status="SCHEDULED", structured_data={
            "items": [{"name": "신발장"}], "site": {"address_main": "인천 새 주소"}, "schedule": {"construction": {"date": "2026-03-21"}}}),
        "nameless_item": seed(db, is_erp_order=True, structured_data={"items": [{}], "parties": None}),
        "not_dict": seed(db, is_erp_order=True, structured_data=None),
        "many_dates": seed(db, status="SCHEDULED", scheduled_date="2026-03-10, 2026-03-11"),
        "odd_date": seed(db, status="SCHEDULED", scheduled_date=" 미정 "),
        "blank_date": seed(db, status="SCHEDULED", scheduled_date=" , "),
        "no_date": seed(db, status="SCHEDULED"),
        "received_time": seed(db, received_time="09:30"),
        "on_hold": seed(db, status="ON_HOLD"),
        "measured_time": seed(db, status="MEASURED", measurement_date="2026-03-06", measurement_time="14:00"),
        "done": seed(db, status="COMPLETED", completion_date="2026-03-07"),
        "as_in": seed(db, status="AS_RECEIVED", as_received_date="2026-03-08"),
        "as_out": seed(db, status="AS_COMPLETED", as_completed_date="2026-03-09"),
        "unknown": seed(db, status="SHIPPED_PENDING", scheduled_date="2026-03-12"),
        "deleted": seed(db, status="DELETED"),
    }


@pytest.mark.parametrize("query", [
    {}, {"status": "RECEIVED"}, {"status": "MEASURED", "limit": "글"}, {"status": "없는상태", "limit": "1"},
    {"start": "2026-03-01", "end": "2026-03-31"}, {"start": "2026-03-05T00:00:00+09:00", "end": "2026-03-09T00:00:00"},
    {"start": "2026-03-20T00:00:00", "end": "2026-03-21"}, {"start": "2026-03-01"}, {"end": "2026-03-01", "limit": "99999"},
])
def test_calendar(db: Any, same: Callable[..., Any], query: dict[str, str]) -> None:
    calendar_seed(db)
    events, status, _ = same("/api/orders", **query)
    assert status == 200 and events


def test_calendar_display_overrides(db: Any, same: Callable[..., Any]) -> None:
    ids = calendar_seed(db)
    events, _, _ = same("/api/orders")
    by_id = {line["id"]: line for line in events}
    assert by_id[ids["erp"]]["title"] == "새 이름 | 010-9999-8888 | 붙박이장 외 1개"
    assert by_id[ids["erp"]]["start"] == "2026-03-05" and by_id[ids["erp"]]["extendedProps"]["scheduled_date"] == "2026-03-20"
    assert by_id[ids["one_item"]]["extendedProps"]["address"] == "인천 새 주소"
    assert by_id[f"{ids['many_dates']}-1-2026-03-11"]["allDay"] is True
    assert by_id[ids["odd_date"]]["start"] == "미정" and ids["blank_date"] in by_id and ids["no_date"] not in by_id
    assert by_id[ids["received_time"]]["start"] == "2026-03-01T09:30:00"
    assert by_id[ids["measured_time"]]["allDay"] is False


def test_calendar_broken_document(db: Any, same: Callable[..., Any]) -> None:
    seed(db, is_erp_order=True, structured_data={"parties": "글"})
    failed, _, _ = same("/api/orders")
    assert failed[0] == "AttributeError"


def nearby_seed(db: Any) -> list[int]:
    return [
        seed(db, status="SCHEDULED", scheduled_date="2099-01-05", lat=37.1, lng=127.1, dates=[("construction", "2099-01-05")]),
        seed(db, address="부산 해운대로 7", status="SCHEDULED", scheduled_date="2099-01-07"),
        seed(db, status="RECEIVED", address="수원시 팔달로 30", dates=[("measurement", "2099-01-06")]),
    ]


@pytest.mark.parametrize("query", [
    {"address": "경기 수원시 팔달로 1", "date": "2099-01-01"},
    {"address": "경기 수원시 팔달로 1", "date": "2099-01-01", "kind": " Measurement "},
    {"address": "경기 수원시", "date": "2099-01-01", "lat": "37.3", "lng": "127.2"},
    {"address": "없는 곳 팔달로", "date": "2099-01-01"},
    {"address": "없는 곳 팔달로", "date": "2099-01-01", "kind": "measurement"},
    {"address": "경기 수원시", "date": "2199-01-01", "kind": "measurement"},
    {"address": "경기 수원시"},
    {"address": "없는 곳", "date": "2199-01-01"},
])
def test_nearby(db: Any, same: Callable[..., Any], query: dict[str, str]) -> None:
    first = nearby_seed(db)[0]
    body, status, _ = same("/api/orders/nearby", **query)
    assert status == 200 and "parcel_suggested" in body
    same("/api/orders/nearby", **query, exclude_id=str(first))


@pytest.mark.parametrize("query", [{}, {"address": "  "}, {"address": "서울", "kind": "배송"}])
def test_nearby_refused(db: Any, same: Callable[..., Any], query: dict[str, str]) -> None:
    body, status, _ = same("/api/orders/nearby", **query)
    assert status == 400 and body["error"] == body["message"]


def test_nearby_answer_that_cannot_be_sent(db: Any, same: Callable[..., Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """거리 답을 JSON 으로 못 바꿔도 옛것처럼 대신 답을 준다."""
    nearby_seed(db)
    for module in (old_nearby, new_nearby):
        monkeypatch.setattr(module, "compute_construction_nearby_success_payload", lambda **_kw: {"x": object()})
    body, status, logs = same("/api/orders/nearby", address="서울 팔달로", date="2099-01-01")
    assert status == 200 and "x" not in body and any("fallback" in line for line in logs)


def test_nearby_without_time_zone(db: Any, same: Callable[..., Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_name: str) -> None:
        raise KeyError("시간대 없음")

    nearby_seed(db)
    monkeypatch.setattr(zoneinfo, "ZoneInfo", broken)
    monkeypatch.setattr(new_nearby, "ZoneInfo", broken)
    _, status, logs = same("/api/orders/nearby", address="서울 팔달로")
    assert status == 200 and any(NO_ZONE in line for line in logs)


@pytest.mark.parametrize("query", [
    {"phone": "010-1111-2222"}, {"phone": " 01011112222 ", "name": "손님", "exclude_order_id": "글"},
    {"address": "경기 수원시 팔달로 12 101동 202호"}, {"phone": "010-0000-9999"}, {},
])
def test_open_orders(db: Any, same: Callable[..., Any], query: dict[str, str]) -> None:
    ids = [seed(db, is_erp_order=True, erp_phone_digits="01011112222", structured_data={"parties": {"customer": {"phone": "010-1111-2222"}},
                                                       "site": {"address_full": "경기 수원시 팔달로 12 101동 202호"}})
           for _ in range(5)]
    body, status, _ = same("/api/orders/open-for-customer", **query)
    assert status == 200 and body["success"] is True
    same("/api/orders/open-for-customer", **{**query, "exclude_order_id": str(ids[-1])})
    if query.get("phone", "").strip() == "010-1111-2222":
        row = body["data"]["orders"][0]
        assert body["data"]["more"] == 2 and "customer_name" not in row
        assert str(row["order_id"]) in row["url"] and str(row["order_id"]) in row["mobile_url"]


def test_open_orders_failure(db: Any, same: Callable[..., Any], monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old_open, new_open):
        monkeypatch.setattr(module, "find_open_orders_with_more", lambda *_a, **_kw: 1 / 0)
    body, status, _ = same("/api/orders/open-for-customer", phone="010-1111-2222")
    assert status == 500 and body == {"success": False, "data": None, "error": "진행 중 주문을 확인하지 못했습니다."}
