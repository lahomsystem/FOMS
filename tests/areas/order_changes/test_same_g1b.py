"""바뀜 목록과 되돌리기의 새 주소가 옛 주소와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 견준다."""

from __future__ import annotations

import datetime
import logging
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask, Request, g, make_response, session
from sqlalchemy.orm import Query

from db import db_session, engine
from foms.api import events as old
from foms.areas.order_changes.routes import change_events, undo
from foms.core.area import one_job
from foms.services.common import dashboard_cache
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderEvent,
    OrderFieldChange,
    OrderMutationReadResource,
    OrderMutationReceipt,
    OrderScheduleDate,
    SecurityLog,
    User,
)
from tests.areas.order_changes.test_same_g1a import Watch, plain

ORDER, OTHER, NOT_DICT, MISSING = 990_001, 990_002, 990_003, 990_099
ADMIN, STAFF, LEFT, NAMELESS, NOBODY = 890_001, 890_002, 890_003, 890_004, 890_099
DAY = datetime.datetime(2026, 1, 2, 3, 4, 5)
TABLES = (
    DomainSideEffectOutbox, OrderMutationReadResource, OrderMutationReceipt, OrderEvent, OrderFieldChange, SecurityLog, OrderScheduleDate, Order, User,
)
DRAWING = "DRAWING_ASSIGNEE_SET"
WHY = {"reason": " 잘못 눌렀음 "}
Answer = tuple[Any, int]
Call = tuple[int | None, tuple[int, ...], str, Any, dict[str, str]]


def call(who: int | None, *where: int, query: str = "", body: Any = WHY, key: str | None = None) -> Call:
    """누가 어느 주소를 무슨 본문으로 부르는지. ``body`` 가 None 이면 깨진 본문을 보낸다."""
    return who, where, query, body, {"Idempotency-Key": key} if key is not None else {}


def clear() -> None:
    """표를 비우고 직원 넷과 주문 셋을 넣는다."""
    db_session.remove()
    for table in TABLES:
        db_session.query(table).delete()
    base = {"received_date": "2026-01-01", "phone": "010-0000-0000", "address": "서울", "product": "장", "is_erp_order": True}
    doc = {
        "assignments": {"drawing_assignee_user_ids": [STAFF, "글자"], "owner_team": "CS"}, "drawing_assignees": [{"id": STAFF}],
        "shipment": {"drawing_managers": ["이영희"], "trip": "1", "construction_time": 9},
        "schedule": {"measurement": {"date": "2026-02-02", "time": "10:00"}}, "flags": {"urgent_reason": "급함"}}
    db_session.add_all([
        User(id=ADMIN, username="kim", password="x", name="김철수", role="ADMIN", is_active=True, team="CS"),
        User(id=STAFF, username="lee", password="x", name="이영희", role="STAFF", is_active=True, team="DRAWING"),
        User(id=LEFT, username="hong", password="x", name="홍길동", role="STAFF", is_active=False, team="DRAWING"),
        User(id=NAMELESS, username="none", password="x", name="", role="STAFF", is_active=True),
        Order(id=ORDER, customer_name="홍길동", structured_data=doc, **base),
        Order(id=OTHER, customer_name="김철수", structured_data=None, **base),
        Order(id=NOT_DICT, customer_name="홍길동", structured_data={"assignments": "글", "shipment": ["글"]}, **base),
    ])


def add_event(number: int, payload: Any, kind: str = DRAWING, order: int = ORDER, who: int | None = STAFF) -> None:
    db_session.add(OrderEvent(id=number, order_id=order, event_type=kind, payload=payload, created_by_user_id=who,
                              created_at=DAY + number * datetime.timedelta(minutes=1)))


def add_change(number: int, path: str, before: str | None, after: str | None, order: int = ORDER, who: int | None = STAFF) -> None:
    db_session.add(OrderFieldChange(id=number, order_id=order, change_set_id=f"s{number}", path=path, path_template=path, op="set",
                                    before_value=before, after_value=after, actor_user_id=who, created_at=DAY))


def saved_rows() -> dict[str, list[dict[str, Any]]]:
    db_session.remove()
    with engine.connect() as conn:
        return {t.__tablename__: [dict(r._mapping) for r in conn.execute(t.__table__.select())] for t in TABLES}


class Run:
    """같은 자료 위에서 옛 주소와 새 주소를 차례로 부르고, 남긴 것이 모두 같은지 본다."""

    def __init__(self, app: Flask, patch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
        self.app, self.patch, self.caplog = app, patch, caplog
        self.log: list[str] = []
        self.on_uuid: Callable[[], Any] = lambda: None
        self.count = 0
        read_body = Request.get_json

        def get_json(request: Request, *args: Any, **kwargs: Any) -> Any:
            self.log.append(f"본문 읽음 {kwargs}")
            return read_body(request, *args, **kwargs)

        def next_uuid() -> uuid.UUID:
            self.count += 1
            self.on_uuid()
            return uuid.UUID(int=self.count)

        patch.setattr(Request, "get_json", get_json)
        patch.setattr(uuid, "uuid4", next_uuid)
        for name in ("invalidate_all_dashboard_slice_caches", "invalidate_dashboard_families"):
            patch.setattr(dashboard_cache, name, lambda *a, _name=name, **k: self.log.append(f"{_name} {a} {k}"))

    def press(self, view: Callable[..., Any], one: Call) -> Answer:
        who, where, query, body, headers = one
        db_session.remove()
        sent = {"json": body} if body is not None else {"data": "{깨진 글", "content_type": "application/json"}
        with self.app.test_request_context(f"/x?{query}", method="POST", headers=headers, **sent), one_job(), Watch(self.log):
            if who is not None:
                session["user_id"] = who
                g.current_user = db_session.get(User, who)
            # 로그인 문은 직원이 아닌 사람을 먼저 돌려보낸다. 그 안쪽 답까지 보려고 문을 벗긴다
            reply = make_response((view.__wrapped__ if who == NOBODY else view)(*where))  # type: ignore[attr-defined]
        self.log.append(f"남은 것 {len(db_session.new)} {len(db_session.dirty)}")
        db_session.commit()
        return (reply.get_json() if reply.is_json else reply.headers.get("Location")), reply.status_code

    def __call__(self, name: str, seed: Callable[[], None], *calls: Call) -> tuple[list[Answer], dict[str, list[dict[str, Any]]]]:
        seen = []
        for module in (old, change_events if hasattr(change_events, name) else undo):
            clear()
            seed()
            db_session.commit()
            db_session.remove()
            self.log.clear()
            self.caplog.clear()
            self.count = 0
            with self.caplog.at_level(logging.ERROR):
                answers = [self.press(getattr(module, name), one) for one in calls]
            seen.append((answers, saved_rows(), list(self.log), [record.getMessage() for record in self.caplog.records]))
        for was, now in zip(*seen, strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1]


@pytest.fixture
def both(app: Flask, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Iterator[Run]:
    yield Run(app, monkeypatch, caplog)


def order_row(rows: dict[str, list[dict[str, Any]]], number: int = ORDER) -> dict[str, Any]:
    return next(row for row in rows["orders"] if row["id"] == number)


def broken() -> Any:
    raise RuntimeError("DB 없음")


# ── 바뀜 목록 ────────────────────────────────────────────────────────


def seed_list() -> None:
    add_event(1, {"target": "workflow.stage", "before": "RECEIVED", "after": "MEASURE", "reason": "까닭"}, "STAGE_CHANGED", who=ADMIN)
    add_event(2, None, "없는 종류", who=None)
    add_event(3, {"before": "", "after": "이영희", "is_override": True, "override_reason": "급함"}, who=STAFF)
    add_event(4, {"target": "schedule.measurement.date", "before": "2026-02-01", "after": None}, "SCHEDULE_CHANGED", who=NOBODY)
    add_event(5, {"n": 5}, "ORDER_CREATED", order=OTHER, who=STAFF)
    add_event(6, {"n": 6}, "ORDER_CREATED", order=MISSING, who=STAFF)
    add_event(7, {"n": 7}, "ORDER_CREATED", who=NAMELESS)


def test_order_change_events(both: Run) -> None:
    answers, _ = both(
        "api_order_change_events", seed_list, call(ADMIN, ORDER), call(STAFF, ORDER), call(ADMIN, ORDER, query="limit=2"),
        call(ADMIN, ORDER, query="limit=0"), call(ADMIN, ORDER, query="limit=9999"), call(ADMIN, MISSING), call(ADMIN, NOT_DICT),
        call(NOBODY, ORDER), call(ADMIN, ORDER, query="limit=abc"), call(NOBODY, ORDER, query="limit=abc"), call(None, ORDER))
    full = answers[0][0]
    assert [line["id"] for line in full["events"]] == [7, 4, 3, 2, 1] and full["total"] == 5
    assert [line["who_name"] for line in full["events"]] == ["", "Unknown", "이영희", "Unknown", "김철수"]
    assert full["events"][2]["is_override"] is True and full["events"][2]["override_reason"] == "급함"
    assert full["events"][3]["payload"] == {} and full["customer_name"] == "홍길동"
    assert [line["id"] for line in answers[1][0]["events"]] == [3]
    assert [body["total"] for body, _ in answers[2:7]] == [2, 1, 5, 1, 0]
    assert answers[5][0]["customer_name"] == f"주문 #{MISSING}"
    assert [status for _, status in answers[7:10]] == [401, 500, 401] and answers[10][1] in (302, 401)


def test_my_change_events(both: Run) -> None:
    answers, _ = both(
        "api_my_change_events", seed_list, call(STAFF), call(ADMIN), call(NAMELESS), call(STAFF, query="limit=1"),
        call(STAFF, query="limit=-3"), call(STAFF, query="limit=99999"), call(NOBODY), call(STAFF, query="limit=abc"), call(None))
    assert [line["customer_name"] for line in answers[0][0]["events"]] == [f"주문 #{MISSING}", "김철수", "홍길동"]
    assert [body["total"] for body, _ in answers[:6]] == [3, 1, 1, 1, 1, 3]
    assert [status for _, status in answers[6:8]] == [401, 500] and answers[8][1] in (302, 401)


@pytest.mark.parametrize(("name", "where", "usual", "most"), [("api_order_change_events", (ORDER,), 100, 500), ("api_my_change_events", (), 200, 1000)])
def test_list_limits(both: Run, monkeypatch: pytest.MonkeyPatch, name: str, where: tuple[int, ...], usual: int, most: int) -> None:
    asked: list[Any] = []
    real = Query.limit
    monkeypatch.setattr(Query, "limit", lambda self, count: asked.append(count) or real(self, count))
    both(name, seed_list, call(ADMIN, *where), call(ADMIN, *where, query="limit=99999"))
    assert [count for count in asked if count != 1] == [usual, most] * 2


@pytest.mark.parametrize("payload", [["목록"], "글", 7])
def test_list_with_odd_payload(both: Run, payload: Any) -> None:
    for name, where in (("api_order_change_events", (ORDER,)), ("api_my_change_events", ())):
        answers, _ = both(name, lambda: add_event(1, payload), call(STAFF, *where))
        assert answers[0][1] == 500 and answers[0][0]["success"] is False


# ── 있었던 일 되돌리기 ─────────────────────────────────────────────────


def seed_undo() -> None:
    add_event(1, {"domain": "DRAWING", "before_ids": [ADMIN, LEFT, "글자", str(STAFF)], "after_ids": [STAFF, "글자"], "before": "김철수", "after": "이영희"})
    add_event(2, {"before_ids": [ADMIN], "after_ids": [ADMIN]})
    add_event(3, {"before": "김철수, 홍길동 ,None,", "after": "이영희"})
    add_event(4, {"before": "None", "after": None})
    add_event(5, {"before": "김철수", "after": "김철수,이영희"})
    add_event(6, {"n": 6}, "STAGE_CHANGED")
    add_event(7, {"after_ids": []}, order=MISSING)
    add_event(8, {"before_ids": [ADMIN], "after_ids": [STAFF]}, who=ADMIN)
    add_event(9, None, order=OTHER)
    add_event(10, {"before_ids": [NAMELESS, STAFF], "after_ids": []}, order=NOT_DICT)


def test_undo_event_refusals_change_nothing(both: Run) -> None:
    answers, rows = both(
        "api_compensate_change_event", seed_undo, call(STAFF, ORDER, 1, body={}), call(STAFF, ORDER, 1, body={"reason": "  "}),
        call(STAFF, ORDER, 1, body=None), call(STAFF, ORDER, 1, body={"reason": 3}), call(STAFF, ORDER, 1, body=[]),
        call(NOBODY, ORDER, 1), call(NOBODY, ORDER, 1, body={}), call(STAFF, ORDER, 99), call(STAFF, OTHER, 1), call(STAFF, ORDER, 8),
        call(NAMELESS, ORDER, 6), call(STAFF, ORDER, 6), call(STAFF, MISSING, 7), call(STAFF, ORDER, 2), call(STAFF, ORDER, 5), call(None, ORDER, 1))
    assert [status for _, status in answers[:5]] == [400, 400, 500, 500, 400]
    assert [status for _, status in answers[5:13]] == [401, 400, 404, 404, 403, 403, 400, 404]
    assert [status for _, status in answers[13:15]] == [409, 409] and "이영희" in answers[14][0]["message"]
    assert order_row(rows)["structured_data"]["assignments"]["drawing_assignee_user_ids"] == [STAFF, "글자"]
    assert len(rows["order_events"]) == 10 and rows["security_logs"] == []


def test_undo_event_by_number(both: Run) -> None:
    answers, rows = both("api_compensate_change_event", seed_undo, call(STAFF, ORDER, 1), call(STAFF, ORDER, 1))
    assert answers[0][1] == 200 and answers[0][0]["new_value"] == [ADMIN, LEFT, STAFF] and answers[1][1] == 409
    doc = order_row(rows)["structured_data"]
    assert sorted(line["id"] for line in doc["drawing_assignees"]) == [ADMIN, STAFF]
    assert sorted(doc["shipment"]["drawing_managers"]) == ["김철수", "이영희"] and doc["shipment"]["trip"] == "1"
    note = max(rows["order_events"], key=lambda row: row["id"])
    assert (note["event_type"], note["payload"]["reason"], note["payload"]["reverted_event_id"]) == ("CHANGE_REVERTED", "잘못 눌렀음", 1)
    assert len(rows["order_events"]) == 11 and len(rows["security_logs"]) == 1


@pytest.mark.parametrize(("number", "order", "ids", "names"), [
    (3, ORDER, [ADMIN], ["김철수"]), (4, ORDER, [], []), (9, OTHER, [], []), (10, NOT_DICT, [NAMELESS, STAFF], ["이영희"])])
def test_undo_event_of_old_shapes(both: Run, number: int, order: int, ids: list[int], names: list[str]) -> None:
    answers, rows = both("api_compensate_change_event", seed_undo, call(ADMIN, order, number))
    doc = order_row(rows, order)["structured_data"]
    assert answers[0][1] == 200 and doc["assignments"]["drawing_assignee_user_ids"] == ids and doc["shipment"]["drawing_managers"] == names


# ── 바뀐 칸 되돌리기 ──────────────────────────────────────────────────


def seed_restore() -> None:
    add_change(1, "schedule.measurement.date", "2026-02-01", "2026-02-02")
    add_change(2, "flags.urgent_reason", None, "급함")
    add_change(3, "payment.deposit", "1", "2")
    add_change(4, "schedule.measurement.time", "긴 글…", "10:00")
    add_change(5, "schedule.measurement.date", "2026-02-01", "2026-03-03")
    add_change(6, "schedule.measurement.date", "2026-02-02", "2026-02-02")
    add_change(7, "shipment.construction_time", "8", "9")
    add_change(8, "shipment.trip", "2", "1", order=MISSING)
    add_change(9, "assignments.owner_team", "DRAWING", "CS", who=ADMIN)
    add_change(10, "shipment.trip", "2", None, order=OTHER, who=None)


def test_restore_refusals_change_nothing(both: Run) -> None:
    answers, rows = both(
        "api_restore_field_change", seed_restore, call(STAFF, ORDER, 1, body={}), call(STAFF, ORDER, 1, body=None),
        call(STAFF, ORDER, 1, body={"reason": None}), call(STAFF, ORDER, 1, body=["글"]), call(NOBODY, ORDER, 1), call(NOBODY, ORDER, 1, body={}),
        call(STAFF, ORDER, 99), call(STAFF, OTHER, 1), call(STAFF, ORDER, 9), call(STAFF, MISSING, 8), call(STAFF, ORDER, 3),
        call(STAFF, ORDER, 4), call(STAFF, ORDER, 7), call(STAFF, ORDER, 5), call(STAFF, ORDER, 6), call(None, ORDER, 1))
    assert [status for _, status in answers[:15]] == [400, 400, 400, 500, 401, 400, 404, 404, 403, 404, 400, 400, 400, 409, 409]
    assert answers[13][0]["error"] != answers[14][0]["error"] and len(rows["order_field_changes"]) == 10
    assert rows["order_events"] == rows["security_logs"] == rows["order_mutation_receipts"] == []


def test_restore_writes_once(both: Run) -> None:
    answers, rows = both(
        "api_restore_field_change", seed_restore, call(STAFF, ORDER, 1, body={"reason": 3}), call(STAFF, ORDER, 1), call(STAFF, ORDER, 2),
        call(ADMIN, ORDER, 9), call(ADMIN, OTHER, 10), call(STAFF, OTHER, 10))
    assert [status for _, status in answers] == [200, 409, 200, 200, 200, 403]
    assert answers[0][0]["data"] == {"path": "schedule.measurement.date", "restored_to": "2026-02-01"}
    doc = order_row(rows)["structured_data"]
    assert (doc["schedule"]["measurement"]["date"], doc["flags"]["urgent_reason"], doc["assignments"]["owner_team"]) == ("2026-02-01", "", "DRAWING")
    assert order_row(rows, OTHER)["structured_data"] == {"shipment": {"trip": "2"}}
    assert [len(rows[name]) for name in ("order_field_changes", "order_events", "security_logs", "order_mutation_receipts")] == [14, 4, 4, 4]
    assert rows["order_events"][0]["payload"]["reason"] == "3"


def test_restore_with_the_same_key(both: Run) -> None:
    long_key = "k" * 70
    answers, rows = both(
        "api_restore_field_change", seed_restore, call(STAFF, ORDER, 1, key=long_key), call(STAFF, ORDER, 2, key="k" * 64),
        call(STAFF, ORDER, 2, key=""), call(STAFF, ORDER, 1, key=long_key))
    assert [status for _, status in answers] == [200, 409, 200, 409] and "동시 수정" in answers[1][0]["error"]
    assert [row["idempotency_key"] for row in rows["order_mutation_receipts"]] == ["k" * 64, None]


def test_restore_looks_again_after_locking(both: Run) -> None:
    """물어본 뒤 잠그기 전에 다른 사람이 값을 바꾸면 덮어쓰지 않는다."""
    def someone_else() -> None:
        body = {"schedule": {"measurement": {"date": "2026-05-05"}}}
        db_session.execute(Order.__table__.update().where(Order.id == ORDER).values(structured_data=body))

    both.on_uuid = someone_else
    answers, rows = both("api_restore_field_change", seed_restore, call(STAFF, ORDER, 1))
    assert answers[0][1] == 409 and "또 바뀌어" in answers[0][0]["error"]
    assert len(rows["order_field_changes"]) == 10 and rows["order_events"] == []


# ── 쓰다가 깨졌을 때 ──────────────────────────────────────────────────


@pytest.mark.parametrize(("name", "seed"), [("api_compensate_change_event", seed_undo), ("api_restore_field_change", seed_restore)])
def test_a_failed_write_leaves_nothing(both: Run, monkeypatch: pytest.MonkeyPatch, name: str, seed: Callable[[], None]) -> None:
    was_new: list[int] = []

    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        was_new.append(1)
        raise RuntimeError("적지 못함")

    for module in (old, undo):
        monkeypatch.setattr(module, "log_handled_exception", lambda: both.log.append("깨진 것을 적음"))
    monkeypatch.setattr(SecurityLog, "__init__", refuse)
    answers, rows = both(name, seed, call(STAFF, ORDER, 1))
    doc = order_row(rows)["structured_data"]
    assert answers[0][1] == 500 and len(was_new) == 2 and both.log.count("깨진 것을 적음") == 1
    assert doc["schedule"]["measurement"]["date"] == "2026-02-02" and doc["drawing_assignees"] == [{"id": STAFF}]
    assert rows["order_mutation_receipts"] == [] and all(row["event_type"] != "CHANGE_REVERTED" for row in rows["order_events"])


@pytest.mark.parametrize("name", ["api_compensate_change_event", "api_restore_field_change", "api_order_change_events", "api_my_change_events"])
def test_without_a_db(both: Run, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """DB 를 얻지 못하면 어디까지 잡고 어디서 터지는지도 옛것과 같다."""
    where = {"api_my_change_events": (), "api_order_change_events": (ORDER,)}.get(name, (ORDER, 1))
    for module in (old, change_events, undo):
        monkeypatch.setattr(module, "get_db", broken)
        monkeypatch.setattr(module, "log_handled_exception", lambda: both.log.append("깨진 것을 적음"))
    caught = name.endswith("change_events")
    if caught:
        answers, _ = both(name, lambda: None, call(STAFF, *where))
        what_failed = "서버에서 문제가 생겼습니다" if name == "api_my_change_events" else "변경 이력을 불러오지 못했습니다"
        assert answers == [({"success": False, "message": f"{what_failed}. 잠시 뒤 다시 해 주세요."}, 500)]
        return
    for module in (old, undo):
        both.log.clear()
        clear()
        db_session.commit()
        with pytest.raises(RuntimeError, match="DB 없음"):
            both.press(getattr(module, name), call(STAFF, *where))
        read = [line for line in both.log if line.startswith("본문 읽음")]
        assert len(read) == (1 if name == "api_compensate_change_event" else 0)
