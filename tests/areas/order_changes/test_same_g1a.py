"""주문에 있었던 일 · 바뀐 칸 · 바꾼 까닭의 새 주소가 옛 주소와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 견준다."""

from __future__ import annotations

import datetime
import logging
import re
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, Request, g, make_response, session
from sqlalchemy import event
from sqlalchemy.orm import Query

from db import db_session, engine
from foms.api import events as old
from foms.areas.order_changes.routes import events as new_events
from foms.areas.order_changes.routes import reasons as new_reasons
from foms.areas.order_changes.service import display_name as new_name
from foms.areas.order_changes.service import field_history, set_reason
from foms.core.area import one_job
from models import (
    Order,
    OrderChangeReason,
    OrderEvent,
    OrderFieldChange,
    SecurityLog,
    User,
)

ORDER, OTHER, EMPTY, MISSING = 960_001, 960_002, 960_003, 960_099
ADMIN, STAFF, NOBODY = 860_001, 860_002, 860_099
DAY = datetime.datetime(2026, 1, 2, 3, 4, 5)
TABLES = (OrderEvent, OrderFieldChange, OrderChangeReason, SecurityLog, Order, User)
_WHEN = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?|datetime\.datetime\([^)]*\)")
Answer = tuple[Any, int]
Both = Callable[..., tuple[list[Answer], dict[str, list[dict[str, Any]]]]]


def change(set_id: str, path: str, before: str | None, after: str | None, **more: Any) -> OrderFieldChange:
    values = {"order_id": ORDER, "op": "set", "actor_user_id": ADMIN, "created_at": DAY, **more}
    return OrderFieldChange(change_set_id=set_id, path=path, path_template=path, before_value=before, after_value=after, **values)


def seed() -> None:
    """빈 표에 주문 셋과 직원 둘, 있었던 일과 바뀐 칸을 넣는다."""
    db_session.remove()
    for table in TABLES:
        db_session.query(table).delete()
    base = {"received_date": "2026-01-01", "phone": "010-0000-0000", "address": "서울", "product": "장", "is_erp_order": True}
    doc = {"schedule": {"measurement": {"date": "2026-02-02"}}}
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    hour = datetime.timedelta(hours=1)
    db_session.add_all([
        User(id=ADMIN, username="kim", password="x", name="김철수", role="ADMIN", is_active=True),
        User(id=STAFF, username="lee", password="x", name="이영희", role="STAFF", is_active=True),
        Order(id=ORDER, customer_name="홍길동", structured_data=doc, **base),
        Order(id=OTHER, customer_name="홍길동", structured_data=None, is_regional=True, **base),
        Order(id=EMPTY, customer_name="홍길동", structured_data={}, **base),
    ])
    for step, (kind, who) in enumerate([("STAGE_CHANGED", ADMIN), ("없는 종류", None), ("STAGE_CHANGED", NOBODY), ("ORDER_CREATED", STAFF)]):
        db_session.add(OrderEvent(order_id=ORDER, event_type=kind, payload={"n": step}, created_by_user_id=who,
                                  created_at=DAY + step * hour))
    db_session.add_all([
        change("a", "schedule.measurement.date", "2026-02-01", "2026-02-02"),
        change("a", "schedule.measurement.date", "2026-02-01", "2026-03-03"),
        change("a", "payment.deposit", "100", "200"), change("a", "totals.deposit_amount", "100", "200"),
        change("b", "payment.deposit", "100", "200"), change("b", "totals.deposit_amount", "100", "300"),
        change("b", "items.0.price", None, "5000", item_name="붙박이장", actor_user_id=None),
        change("c", "notes", "", "첫 글", actor_user_id=STAFF), change("a", "notes", "첫 글", "둘째 글", op="clear"),
        change("d", "notes", "1", "2", order_id=OTHER, actor_user_id=STAFF),
        change("fresh", "notes", "1", "2", actor_user_id=STAFF, created_at=now - hour),
        change("late", "notes", "1", "2", actor_user_id=STAFF, created_at=now - 25 * hour),
        OrderChangeReason(change_set_id="b", order_id=ORDER, reason_code="other", reason_note="까닭", actor_user_id=ADMIN),
    ])
    db_session.commit()
    db_session.remove()


def saved_rows() -> dict[str, list[dict[str, Any]]]:
    db_session.remove()
    with engine.connect() as conn:
        return {t.__tablename__: [dict(r._mapping) for r in conn.execute(t.__table__.select())] for t in TABLES}


def plain(value: Any) -> str:
    """돌릴 때마다 달라지는 때만 지운 글자."""
    return _WHEN.sub("<때>", repr(value))


class Watch:
    """나간 SQL 과 커밋 · 되돌리기를 차례대로 적는다."""

    def __init__(self, log: list[str]) -> None:
        self.hooks: list[tuple[str, Any]] = [
            ("after_cursor_execute", lambda _c, _cur, sql, values, _ctx, _many: log.append(f"{sql} {plain(values)}")),
            ("commit", lambda _c: log.append("커밋")),
            ("rollback", lambda _c: log.append("되돌리기")),
        ]

    def __enter__(self) -> None:
        for name, hook in self.hooks:
            event.listen(engine, name, hook)

    def __exit__(self, *_error: object) -> None:
        for name, hook in self.hooks:
            event.remove(engine, name, hook)


@pytest.fixture
def both(app: Flask, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Iterator[Both]:
    """같은 자료 위에서 옛 주소와 새 주소를 차례로 부른다. ``calls`` 는 (누구, 주문, 주소 뒤에 붙는 글, 본문)."""
    log: list[str] = []
    read_body = Request.get_json

    def get_json(self: Request, *args: Any, **kwargs: Any) -> Any:
        log.append("본문 읽음")
        return read_body(self, *args, **kwargs)

    monkeypatch.setattr(Request, "get_json", get_json)

    def press(view: Callable[..., Any], who: int | None, order: int | None, query: str, body: Any) -> Answer:
        db_session.remove()
        sent = {"json": body} if body is not None else {"data": "{깨진 글"}
        with app.test_request_context(f"/x?{query}", method="POST", **sent), one_job(), Watch(log):
            if who is not None:
                session["user_id"] = who
                g.current_user = db_session.get(User, who)  # 요청이 시작될 때 앱이 하는 일
            reply = make_response(view() if order is None else view(order))
        db_session.commit()
        return (reply.get_json() if reply.is_json else reply.headers.get("Location")), reply.status_code

    def run(name: str, *calls: tuple[int | None, int | None, str, Any]) -> tuple[list[Answer], dict[str, Any]]:
        seen = []
        new = new_events if hasattr(new_events, name) else new_reasons
        for module in (old, new):
            seed()
            log.clear()
            caplog.clear()
            with caplog.at_level(logging.ERROR):
                answers = [press(getattr(module, name), *call) for call in calls]
            seen.append((answers, saved_rows(), list(log), [record.getMessage() for record in caplog.records]))
        for was, now in zip(*seen, strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1]

    yield run


def broken_db() -> Any:
    raise RuntimeError("DB 없음")


def test_events(both: Both) -> None:
    answers, _ = both(
        "api_order_events", (STAFF, ORDER, "", None), (STAFF, ORDER, "limit=2", None), (STAFF, ORDER, "limit=0", None),
        (STAFF, ORDER, "limit=999", None), (STAFF, ORDER, "event_type=STAGE_CHANGED,%20ORDER_CREATED%20,,", None),
        (STAFF, ORDER, "event_type=,", None), (STAFF, MISSING, "", None), (STAFF, ORDER, "limit=abc", None), (None, ORDER, "", None))
    assert [len(body["events"]) for body, _ in answers[:7]] == [4, 2, 1, 4, 3, 4, 0]
    assert [line["created_by_name"] for line in answers[0][0]["events"]] == ["이영희", None, None, "김철수"]
    assert answers[7][1] == 500 and "abc" not in str(answers[7][0]) and answers[8][1] in (302, 401)


def test_event_limit_stops_at_200(both: Both, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[Any] = []
    real = Query.limit
    with monkeypatch.context() as patch:
        patch.setattr(Query, "limit", lambda self, count: asked.append(count) or real(self, count))
        both("api_order_events", (STAFF, ORDER, "limit=999", None))
    assert asked.count(200) == 2


def test_field_changes(both: Both) -> None:
    answers, _ = both("api_order_field_changes", *[
        (who, order, "", None) for who, order in
        [(ADMIN, ORDER), (STAFF, ORDER), (ADMIN, EMPTY), (ADMIN, OTHER), (ADMIN, MISSING), (NOBODY, ORDER), (None, ORDER)]])
    full, mine, empty, other, no_order, no_user, _guest = answers
    sets = {line["change_set"]: line for line in full[0]["data"]["change_sets"]}
    assert list(sets) == ["late", "fresh", "a", "c", "b"] and full[0]["data"]["truncated"] is False
    assert len(sets["a"]["changes"]) == 4 and len(sets["b"]["changes"]) == 3
    assert {line["restorable"] for line in sets["a"]["changes"]} == {True, False}
    assert [line["first_fill"] for line in sets["c"]["changes"]] == [True]
    assert sets["b"]["reason"]["note"] == "까닭" and sets["a"]["reason"] is None and sets["a"]["actor"]["username"] == "kim"
    assert [line["change_set"] for line in mine[0]["data"]["change_sets"]] == ["late", "fresh", "c"]
    assert empty == ({"success": True, "data": {"change_sets": [], "truncated": False}}, 200)
    assert len(other[0]["data"]["change_sets"]) == 1 and no_order[1] == 404 and no_user[1] in (302, 401)


@pytest.mark.parametrize(("sets", "rows"), [(5, 2), (4, 2), (2, 4), (6, 1)])
def test_field_changes_are_cut(both: Both, monkeypatch: pytest.MonkeyPatch, sets: int, rows: int) -> None:
    for module in (old, field_history):
        monkeypatch.setattr(module, "_FIELD_CHANGE_SET_LIMIT", sets)
        monkeypatch.setattr(module, "_FIELD_CHANGE_ROW_LIMIT", rows)
    ((body, _),), _ = both("api_order_field_changes", (ADMIN, ORDER, "", None))
    found = body["data"]["change_sets"]
    assert len(found) <= sets and body["data"]["truncated"] is (len(found) >= sets)
    assert max(len(line["changes"]) for line in found) <= rows
    assert any(line["truncated"] for line in found) is (rows < 4)


def test_field_changes_limits_are_the_same() -> None:
    for name in ("_FIELD_CHANGE_SET_LIMIT", "_FIELD_CHANGE_ROW_LIMIT"):
        assert getattr(field_history, name) == getattr(old, name)


def test_user_is_gone_after_login(both: Both, monkeypatch: pytest.MonkeyPatch) -> None:
    """로그인 확인을 지난 뒤 직원 줄을 못 찾으면 401 이다. 본문은 읽지 않는다."""
    for name, module in [("api_order_field_changes", new_events), ("api_set_order_change_reason", new_reasons)]:
        for place in (old, module):
            monkeypatch.setattr(place, name, getattr(place, name).__wrapped__)
        answers, _ = both(name, (NOBODY, ORDER, "", {}), (None, ORDER, "", {}), (NOBODY, MISSING, "", {}))
        assert [status for _, status in answers] == [401, 401, 404]


def test_set_reason(both: Both) -> None:
    good = {"change_set": "fresh", "code": "customer_request", "note": " 손님이 바꿔 달라고 함 "}
    answers, rows = both(
        "api_set_order_change_reason",
        (STAFF, MISSING, "", good), (STAFF, ORDER, "", {**good, "code": "없는 까닭"}), (STAFF, ORDER, "", None),
        (STAFF, ORDER, "", {**good, "change_set": "d"}), (STAFF, ORDER, "", {"code": "customer_request"}),
        (STAFF, ORDER, "", {**good, "change_set": "a"}), (STAFF, ORDER, "", {**good, "change_set": "late"}),
        (STAFF, ORDER, "", good), (STAFF, ORDER, "", good), (STAFF, ORDER, "", [1]), (None, ORDER, "", good))
    assert [status for _, status in answers[:10]] == [404, 400, 400, 404, 404, 403, 410, 200, 409, 500]
    assert answers[7][0]["data"]["reason"]["code"] == "customer_request"
    assert [line["change_set_id"] for line in rows["order_change_reasons"]] == ["b", "fresh"]
    (record,) = [line for line in rows["security_logs"] if line["action"] == "ORDER_CHANGE_REASON_SET"]
    assert record["user_id"] == STAFF and record["target_id"] == ORDER and record["detail"]["change_set"] == "fresh"


def test_admin_may_explain_another_persons_save(both: Both) -> None:
    answers, _ = both("api_set_order_change_reason", (ADMIN, ORDER, "", {"change_set": "fresh", "code": "other", "note": "까닭"}))
    assert answers[0][1] == 200 and answers[0][0]["data"]["reason"]["note"] == "까닭"


def test_record_is_saved_together_with_the_reason(both: Both, monkeypatch: pytest.MonkeyPatch) -> None:
    """활동 기록은 혼자 저장하지 않고 까닭과 함께 저장한다."""
    asked = []
    for place in (old, set_reason):
        monkeypatch.setattr(place, "log_access", lambda *args, **more: asked.append((args, more)))
    both("api_set_order_change_reason", (STAFF, ORDER, "", {"change_set": "fresh", "code": "other", "note": "까닭"}))
    was, now = asked
    assert now == was and now[1]["auto_commit"] is False


def test_reason_codes_and_stats(both: Both) -> None:
    both("api_change_reason_codes", (STAFF, None, "", None))
    answers, _ = both("api_change_reason_stats", *[
        (ADMIN, None, query, None) for query in ("", "days=0", "days=-3", "days=7", "days=999", "days=abc")], (STAFF, None, "", None))
    assert [body["data"]["days"] for body, _ in answers[:6]] == [30, 30, 1, 7, 365, 30]


@pytest.mark.parametrize("name", ["api_order_events", "api_order_field_changes", "api_set_order_change_reason", "api_change_reason_stats"])
def test_crash_is_answered_with_500(both: Both, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    for module in (old, new_events, new_reasons):
        monkeypatch.setattr(module, "get_db", broken_db)
    ((body, status),), _ = both(name, (ADMIN, None if name.endswith("stats") else ORDER, "", {}))
    assert status == 500 and body["success"] is False and "잠시 뒤 다시 해 주세요." in str(body) and "DB 없음" not in str(body)


PLACES = ["parties.customer.name", "parties.customer.customer_name", "parties.buyer.name", "parties.orderer.name",
          "parties.manager.name", "customer.name", "customer.customer_name", "orderer.name", "contact.name", "client_name",
          "client", "name", "customer", "customer_name", "orderer_name", "order.customer_name"]


def order_with(places: list[str], column: Any = "칸 이름") -> SimpleNamespace:
    """고른 자리마다 그 자리의 이름을 적은 주문."""
    doc: dict[str, Any] = {}
    for place in places:
        *holders, last = place.split(".")
        spot = doc
        for holder in holders:
            spot = spot.setdefault(holder, {})
        spot[last] = f" {place} "
    return SimpleNamespace(id=ORDER, structured_data=doc, customer_name=column)


def test_display_name_each_place() -> None:
    """앞자리부터 하나씩 비우며 다음 이름이 나오는지 본다."""
    for start, place in enumerate(PLACES):
        # customer 가 글자인 주문에는 customer 안쪽 자리가 없다
        places = [p for p in PLACES[start:] if p == "customer" or not p.startswith("customer.")] if place == "customer" else [
            p for p in PLACES[start:] if p != "customer"]
        order = order_with(places)
        assert new_name.get_order_display_name(order) == old.get_order_display_name(order) == place


@pytest.mark.parametrize("doc", [None, [], "글", {}, {"parties": []}, {"parties": {"customer": "홍길동"}}, {"customer": {}},
                                 {"customer": {"x": 1}}, {"name": " ERP Beta "}, {"name": "beta", "client": 7}, {"client": 0}])
@pytest.mark.parametrize("column", ["홍길동", "erp_beta", "  ", None])
def test_display_name_odd_values(doc: Any, column: Any) -> None:
    order = SimpleNamespace(id=ORDER, structured_data=doc, customer_name=column)
    assert new_name.get_order_display_name(order) == old.get_order_display_name(order)
    assert new_name.get_order_display_name(None) == old.get_order_display_name(None) == ""
