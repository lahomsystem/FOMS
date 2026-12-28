"""저장 뒤 내역 · 알림 · 금액 계산이 옛 코드와 같은 답 · 같은 줄을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import datetime
import itertools
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, session

from db import db_session
from foms.api import erp_orders_structured as old_api
from foms.areas.order_save.queries import save_events as new_queries
from foms.areas.order_save.service import detail_payload as new_detail
from foms.areas.order_save.service import form_projection as new_form
from foms.areas.order_save.service import save_events as new_events
from foms.services import erp_order_detail as old_detail
from foms.services.orders import structured_form_projection as old_form
from models import Order, OrderEvent, User
from tests.support.new_names import find

WEB = Flask("s1b")
WEB.secret_key = "s1b"


class Bag:
    """이벤트만 받아 두는 가짜 세션."""

    def __init__(self) -> None:
        self.rows: list[tuple] = []

    def add(self, row: OrderEvent) -> None:
        self.rows.append((row.order_id, row.event_type, row.payload, row.created_by_user_id))


def _logged(caplog: pytest.LogCaptureFixture) -> list[tuple]:
    lines = [(r.name, r.levelname, r.getMessage()) for r in caplog.records]
    caplog.clear()
    return lines


def _outcome(call: Any) -> Any:
    try:
        return call()
    except Exception as e:  # noqa: BLE001 — 예외 종류와 글을 견준다
        return type(e).__name__, str(e)


SAVED: tuple[Any, ...] = (
    {}, {"flags": {"urgent": True, "urgent_reason": "빨리"}}, {"flags": "글자"},
    {"schedule": {"measurement": {"date": "2030-01-02", "time": "10:00"}}},
    {"schedule": {"measurement": {"date": "2030-01-02", "time": "11:00"}}}, {"schedule": "글자"},
    {"assignments": {"owner_team": "CS"}}, {"assignments": {"owner_team": "DRAWING"}}, {"assignments": "글자"},
)


@pytest.mark.parametrize("user_id", (None, 850_001))
def test_record_structured_events(caplog: pytest.LogCaptureFixture, user_id: Any) -> None:
    order = SimpleNamespace(id=950_001)
    for old_sd, new_sd in itertools.product(SAVED, SAVED):
        old_bag, new_bag = Bag(), Bag()
        with WEB.test_request_context():
            if user_id:
                session["user_id"] = user_id
            old_api._record_structured_events(old_bag, order, old_sd, new_sd)
        old_log = _logged(caplog)
        new_events.record_structured_events(new_bag, order, old_sd, new_sd, user_id)
        assert new_bag.rows == old_bag.rows, (old_sd, new_sd)
        assert _logged(caplog) == old_log, (old_sd, new_sd)


def _people() -> None:
    for user_id, name in ((850_001, "지어낸이"), (850_002, "")):
        db_session.add(User(id=user_id, username=f"s1b{user_id}", password="x", name=name, role="STAFF"))
    db_session.commit()


def test_actor_name(app: Flask) -> None:
    _people()
    seen = []
    for user_id, username in itertools.product((None, 0, 850_001, "850001", 850_002, 850_009), (None, "로그인명")):
        with WEB.test_request_context():
            session.update({"user_id": user_id, "username": username})
            old = old_api._actor_name(db_session)
        assert new_queries.read_actor_name(db_session, user_id, username) == old, (user_id, username)
        seen.append(old)
    assert (850_001, "지어낸이") in seen and (None, "SYSTEM") in seen


DATES: tuple[Any, ...] = (
    None, {}, {"schedule": None}, {"schedule": "글자"}, {"schedule": {"construction": {"date": "2030-02-01"}}},
    {"schedule": {"construction": {"date": "2030-02-02"}}}, {"schedule": {"construction": "글자"}},
)


@pytest.mark.parametrize("broken", (False, True))
def test_change_alerts(app: Flask, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
                       broken: bool) -> None:
    _people()
    calls: list[Any] = []

    def alert(*args: Any, **kwargs: Any) -> tuple:
        calls.append((args[1:], kwargs))
        if broken:
            raise ValueError("알림 고장")
        return {"ok": 1}, True

    for module in (old_api, new_events):
        monkeypatch.setattr(module, "apply_drawing_order_change_alert", alert)
        monkeypatch.setattr(module, "apply_production_change_alert", alert)
    order = SimpleNamespace(id=950_001)
    extra = {"old_notes": "가", "new_notes": "나", "old_is_regional": False, "new_is_regional": True,
             "old_construction_type": None, "new_construction_type": "방문"}
    who = {"session_user_id": 850_001, "session_username": "로그인명"}
    for old_sd, new_sd in itertools.product(DATES, DATES):
        with WEB.test_request_context():
            session.update({"user_id": 850_001, "username": "로그인명"})
            old = (old_api._emit_drawing_order_change_if_needed(db_session, order, old_sd, new_sd, **extra),
                   old_api._emit_production_change_if_needed(db_session, order, old_sd, new_sd))
        old_seen, old_log = calls[:], _logged(caplog)
        calls.clear()
        new = (new_events.emit_drawing_order_change_if_needed(db_session, order, old_sd, new_sd, **extra, **who),
               new_events.emit_production_change_if_needed(db_session, order, old_sd, new_sd, **who))
        assert (new, calls, _logged(caplog)) == (old, old_seen, old_log), (old_sd, new_sd)
        calls.clear()


def test_event_actor_user_id() -> None:
    assert new_events.event_actor_user_id() == old_api._event_actor_user_id() is None
    for value in (None, 0, 850_001, "850001", "글자", "", -1):
        with WEB.test_request_context():
            session["user_id"] = value
            assert new_events.event_actor_user_id() == old_api._event_actor_user_id(), value


def _order(sd: dict, **columns: Any) -> Order:
    base = {"id": 950_001, "customer_name": "임시 손님", "phone": "000-0000-0000", "address": "-", "product": "미정",
            "received_date": "2030-01-01", "status": "RECEIVED", "is_erp_order": True, "structured_data": sd}
    order = Order(**{**base, **columns})
    db_session.add(order)
    db_session.flush()
    return order


def _state(order: Order) -> tuple:
    db_session.flush()
    events = db_session.query(OrderEvent).filter(OrderEvent.order_id == order.id).order_by(OrderEvent.id).all()
    return (order.status, order.customer_name, order.phone, order.address, order.product,
            [(e.event_type, e.payload, e.created_by_user_id) for e in events])


FINALS: tuple[Any, ...] = (
    None, {}, {"meta": "글자"}, {"meta": {"draft": False}},
    {"meta": {"draft": True}, "workflow": {"stage": "MEASURE"}, "items": [{"product_name": "붙박이장"}],
     "parties": {"customer": {"name": "지어낸손님", "phone": "010-0000-0001"}}, "site": {"address_full": "지어낸 주소"}},
    {"meta": {"draft": True}, "workflow": {"stage": "없는단계"}, "items": [{"product_name": "미정"}], "site": "글자"},
)


def _run_finalize(module: Any, structured: Any, before: Any, cookie: Any) -> tuple:
    now = datetime.datetime(2030, 3, 1, 1, 2, 3)
    given = copy.deepcopy(structured)
    with WEB.test_request_context():
        session["user_id"] = 850_001
        if cookie is not None:
            session["erp_draft_order_id"] = cookie
        order = _order({})
        first = find(module, "_finalize_draft_state")(order, given, now, copy.deepcopy(before))
        again = find(module, "_finalize_draft_state")(order, copy.deepcopy(structured), now, copy.deepcopy(before))
        find(module, "_emit_draft_created_event")(db_session, order.id, "ADD_ORDER")
        answer = (first, again, given, dict(session), _state(order))
    db_session.rollback()
    return answer


def test_finalize_and_events(app: Flask) -> None:
    _people()
    befores = (None, {"meta": {"draft": True}, "workflow": {"stage": "DRAWING"}})
    cookies = (None, 950_001, 950_002, [950_001, 950_002], "950001", "글자")
    for structured, before, cookie in itertools.product(FINALS, befores, cookies):
        old = _outcome(lambda: _run_finalize(old_api, structured, before, cookie))
        db_session.rollback()
        new = _outcome(lambda: _run_finalize(new_events, structured, before, cookie))
        db_session.rollback()
        assert new == old, (structured, before, cookie)


def test_order_created_without_session(caplog: pytest.LogCaptureFixture) -> None:
    old_api._emit_order_created_event(Order())
    old_log = _logged(caplog)
    new_events._emit_order_created_event(Order())
    assert _logged(caplog) == old_log != []


MONEY: tuple[Any, ...] = (
    None, "", "글자", 0, 1000, -500, 12.7, "1,000원", "-3000", "2.5", "  700 ", True, [], {},
)


def test_recompute_totals() -> None:
    for price, free, discount, deposit in itertools.product(MONEY, MONEY[:9], MONEY[:9], (None, "", -500, "1,000")):
        sd = {"items": [{"price": price}, {"price": 300}, "글자"],
              "payment": {"free_input": free, "discount": discount, "deposit": deposit},
              "totals": {"items_total": 999}}
        old_sd, new_sd = copy.deepcopy(sd), copy.deepcopy(sd)
        old = _outcome(lambda: old_form.recompute_totals(old_sd))
        assert _outcome(lambda: new_form.recompute_totals(new_sd)) == old, sd
        assert new_sd == old_sd, sd
    for odd in ({}, {"items": "글자"}, {"items": None, "payment": "글자"}, {"payment": {"free_input": "착불"}}):
        assert new_form.recompute_totals(copy.deepcopy(odd)) == old_form.recompute_totals(copy.deepcopy(odd)), odd
    for item in (None, "글자", {}, *({"price": value} for value in MONEY)):
        assert _outcome(lambda: new_form._coerce_item_price(item)) == _outcome(lambda: old_form._coerce_item_price(item))


def test_detail_payload_rows() -> None:
    values = (None, "", {}, {"a": 1}, '{"a": 1}', "깨진 글", "[1]", "3", [1], 3)
    for value in values:
        row = SimpleNamespace(id=950_001, structured_data=value)
        old = old_detail._extract_row_id_and_structured_data(row)
        assert new_detail._extract_row_id_and_structured_data(row) == old, value
        assert new_detail._extract_row_id_and_structured_data((950_001, value)) == \
            old_detail._extract_row_id_and_structured_data((950_001, value)), value


def test_project_structured_form() -> None:
    samples: tuple[Any, ...] = (
        None, {}, {"items": [{"price": "1,000"}], "payment": {"deposit": 100, "deposit_confirmed": True}},
        {"items": [{"price": 500}], "payment": "글자", "workflow": {"stage": "DRAWING"}, "partner_intake": {"by": "가"}},
    )
    for old_sd, new_sd in itertools.product(samples, (value for value in samples if value is not None)):
        old_args, new_args = copy.deepcopy((old_sd, new_sd)), copy.deepcopy((old_sd, new_sd))
        assert new_form.project_structured_form(*new_args) == old_form.project_structured_form(*old_args)
        assert new_args == old_args, (old_sd, new_sd)
