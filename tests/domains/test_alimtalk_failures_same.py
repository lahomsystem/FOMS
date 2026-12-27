"""손님에게 못 간 안내 화면에 넘기는 값과 오간 SQL 이 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import datetime
import itertools

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.areas.alimtalk.routes import failures as new
from foms.areas.alimtalk.service import failures as rows
from foms.web.admin import alimtalk_failures as old
from models import DomainSideEffectOutbox, Order, OrderEvent, User
from tests.support.session_login import login_new_user

NOW = datetime.datetime(2026, 9, 10, 3, 0, 0)
ENDPOINT = "admin.alimtalk_failures"
QUERIES = ["", "?page=2", "?page=9", "?page=0", "?page=x", "?kind=measure", "?kind=share", "?kind=x", "?days=1", "?days=30", "?days=x", "?days=9999",
           "?kind=share&days=3&page=2"]


def _plant(people: list[int], count: int) -> None:
    orders = [Order(received_date=NOW.date(), customer_name=name, phone="010-0000-0000", address="서울", product="가구", status="ERPORDER",
                    is_erp_order=True, structured_data={"parties": {"customer": {"name": name, "phone": "010-0000-0000"}}})
              for name in ("홍길동", "김철수", "이영희")]
    db_session.add_all(orders)
    db_session.flush()
    kinds = [("ALIMTALK_FAILED", {"error": "invalid_phone"}), ("ALIMTALK_FAILED", {"error": "in_flight"}),
             ("SHARE_ALIMTALK", {"status": "failed", "error": "balance", "kind": "drawing"}), ("SHARE_SMS", {"status": "sent", "kind": "estimate"}),
             ("SHARE_SMS", {"status": "failed", "error": "network", "kind": "estimate"}), ("ALIMTALK_SENT", {"error": None})]
    events: list = []
    for i in range(count):
        kind, payload = kinds[i % len(kinds)]
        events.append(OrderEvent(order_id=orders[i % 3].id, event_type=kind, payload={**payload, "dedupe_key": f"k{i}"},
                                  created_by_user_id=[None, *people][i % (len(people) + 1)],
                                  created_at=NOW - datetime.timedelta(hours=i // 2)))
    db_session.add_all(events)
    db_session.flush()
    for i, status in ((0, "PENDING"), (6, "DEAD"), (12, "DONE")) if count else ():
        db_session.add(DomainSideEffectOutbox(source_domain="ORDER_EVENT", order_event_id=events[i].id, effect_type="ALIMTALK_SEND", status=status,
                                              dedupe_key=f"k{i}", provider_idempotency_key=f"k{i}", payload={"order_id": events[i].order_id}))
    db_session.commit()


@pytest.fixture
def see(app, monkeypatch):
    """같은 주소를 옛 view 와 새 view 로 열어 화면에 넘긴 값과 SQL 을 견준다."""
    client = app.test_client()
    shown: list = []
    for home in (old, new):
        monkeypatch.setattr(home, "now_utc_naive", lambda: NOW)
        monkeypatch.setattr(home, "render_template", lambda _template, **values: shown.append(values) or "그림")

    def open_with(view, query):
        said: list[str] = []
        shown.clear()
        db_session.remove()
        monkeypatch.setitem(app.view_functions, ENDPOINT, view)

        def note(conn, cursor, statement, parameters, *rest):
            said.append((statement, str(parameters)))

        event.listen(engine, "before_cursor_execute", note)
        try:
            answer = client.get("/admin/alimtalk-failures" + query)
        finally:
            event.remove(engine, "before_cursor_execute", note)
        return answer.status_code, answer.headers.get("Location"), repr(shown), said

    def both(query=""):
        open_with(old.alimtalk_failures, query)  # 로그인하고 처음 여는 화면만 마지막 접속 시각을 적으니 미리 한 번 연다.
        before, after = (open_with(home.alimtalk_failures, query) for home in (old, new))
        assert after == before
        return after

    return client, both


@pytest.mark.parametrize("count, truncated", [(0, False), (40, False), (298, False), (299, True), (420, True)])
def test_screen_values_same(app, see, count, truncated):
    client, both = see
    with app.app_context():
        people = [login_new_user(client, name) for name in ("staff_a", "boss")]
        _plant(people, count)
    for query in QUERIES:
        status, _, shown, _ = both(query)
        assert status == 200, query
    first = both("?days=30")
    assert f"'truncated': {truncated}" in first[2]


@pytest.mark.parametrize("role", [None, "STAFF", "MANAGER"])
def test_who_may_open_same(app, see, role):
    client, both = see
    if role:
        with app.app_context():
            login_new_user(client, "staff_b", role=role)
    assert both()[2] == "[]"


ERRORS = [None, "", "in_flight", "balance", "처음 보는 까닭"]
KINDS = [None, "", "drawing", "estimate", "bundle", "모르는 종류"]


@pytest.mark.parametrize("event_type", ["ALIMTALK_FAILED", "ALIMTALK_SENT", "SHARE_ALIMTALK", "SHARE_SMS"])
def test_one_row_words_same(event_type):
    """상태와 까닭이 어긋나게 남은 기록도 옛 코드와 똑같이 가르고 똑같은 말로 적는지 본다."""
    for status, error, kind, manual, by in itertools.product([None, "failed", "sent", "in_flight"], ERRORS, KINDS, [None, True], [None, 3]):
        one = OrderEvent(event_type=event_type, created_by_user_id=by,
                         payload={"status": status, "error": error, "kind": kind, "manual": manual})
        for name in ("_is_failure", "_kind_label", "_reason_label", "_source_label"):
            assert getattr(rows, name)(one) == getattr(old, name)(one), (name, one.payload)


def test_whole_row_same():
    """지운 주문, 전화가 빠지거나 이상하게 남은 주문, 이름 없는 사람도 옛 코드와 똑같은 한 줄이 되는지 본다."""
    people = {3: User(id=3, username="staff_a", name="이영희"), 4: User(id=4, username="staff_b", name="")}
    shapes: list = [None, [], {}, {"parties": None}, {"parties": []}, {"parties": {"customer": None}}, {"parties": {"customer": "홍길동"}},
                    {"parties": {"customer": {"phone": ""}}}, {"parties": {"customer": {"phone": " 010-0000-0002 "}}}]
    orders = {i: Order(id=i, customer_name=name, phone=phone, structured_data=shape)
              for i, (shape, (name, phone)) in enumerate(itertools.product(shapes, [("홍길동", "010-0000-0001"), ("", None), (None, "  ")]), start=1)}
    states = {"a": "PENDING", "b": "DEAD", "c": "PROCESSING", "d": "FAILED", "e": "DONE", "": "PENDING"}
    seen = set()
    for number, by, key in itertools.product([None, *orders, 999], [None, 3, 4, 5], [None, *states, "없는 열쇠"]):
        for event_type in ("ALIMTALK_FAILED", "SHARE_SMS"):
            one = OrderEvent(id=1, order_id=number, event_type=event_type, payload={"error": "balance", "dedupe_key": key},
                             created_by_user_id=by, created_at=NOW if by else None)
            row = rows._row(one, orders, states, people)
            assert row == old._row(one, orders, states, people), (number, by, key)
            seen |= {row["state"], row["phone"], row["actor"], row["customer_name"]}
    assert {"다시 시도 중", "최종 실패", "-", "010-0000-0001", "010-0000-0002", "이영희", "staff_b", "(삭제된 주문)"} <= seen
