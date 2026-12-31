"""관리자 뚫기의 판정 · 기록 · 답과 저절로 생기는 할 일이 옛 코드와 같은지 나란히 돌려 본다."""

from __future__ import annotations

import dataclasses
import itertools
import logging
import re
import time
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Response, jsonify
from sqlalchemy import event
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.api.orders import stage_override_admin as old_reply
from foms.areas.order_stage.service import admin_override as new_override
from foms.areas.order_stage.service import admin_override_reply as new_reply
from foms.areas.order_stage.service import auto_tasks as new_tasks
from foms.services.orders import admin_override as old_override
from foms.services.orders import erp_automation as old_tasks
from models import Order, OrderEvent, OrderMutationReceipt, OrderTask, SecurityLog, User

ORDER_IDS = itertools.count(890_001)
USERS = itertools.count(780_001)
#: 돌릴 때마다 달라지는 값(고유 번호 · 시각 · 지문).
_MOVING = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{64}"
    r"|\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d[^\"',}]*|datetime\.datetime\([^)]*\)")


def _user(role: str = "ADMIN") -> User:
    n = next(USERS)
    user = User(id=n, username=f"same-t2a-{n}", password="x", name="작업자", role=role, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _order(stage: str = "MEASURE", **sd: Any) -> Order:
    order = Order(id=next(ORDER_IDS), received_date="2026-01-01", customer_name="손님", phone="010-0000-0000",
                  address="서울", product="장", status=stage, erp_stage_code=stage, is_erp_order=True,
                  structured_data={"workflow": {"stage": stage}, **sd})
    db_session.add(order)
    db_session.commit()
    return order


def _answer(got: Any) -> Any:
    """옛 응답과 새 ``(본문, 번호)`` 를 화면이 받는 글자로 바꾼다."""
    if got is None:
        return None
    body, status = got if isinstance(got, tuple) else (got, got.status_code)
    if not isinstance(body, Response):
        body = jsonify(body)
    return body.get_data(as_text=True), status


@pytest.fixture
def trace() -> Iterator[list[str]]:
    """DB 에 보낸 글과 커밋 · 되감기를 차례대로 적는다."""
    engine, seen = db_session.get_bind(), []

    def on_sql(conn: Any, cursor: Any, statement: str, *rest: Any) -> None:
        seen.append(re.sub(r"\s+", " ", statement))

    def on_commit(conn: Any) -> None:
        seen.append("COMMIT")

    def on_rollback(conn: Any) -> None:
        seen.append("ROLLBACK")

    hooks = (("before_cursor_execute", on_sql), ("commit", on_commit), ("rollback", on_rollback))
    for name, hook in hooks:
        event.listen(engine, name, hook)
    yield seen
    for name, hook in hooks:
        event.remove(engine, name, hook)


def _records(order_ids: list[int], user_id: int) -> list[Any]:
    """주문 · 사건 · 감사 · 영수증에 남은 것."""
    db_session.expire_all()
    rows: list[Any] = []
    for order_id in order_ids:
        order = db_session.get(Order, order_id)
        rows.append((order.status, order.original_status, order.erp_stage_code, order.structured_data,
                     order.mutation_version, order.deleted_at is None))
        for e in db_session.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id):
            rows.append((e.event_type, repr(e.payload), e.created_by_user_id))
    for log in db_session.query(SecurityLog).filter_by(user_id=user_id).order_by(SecurityLog.id):
        rows.append((log.action, log.message, repr(log.detail), log.target_type, log.target_id))
    for r in db_session.query(OrderMutationReceipt).filter_by(actor_user_id=user_id).order_by(OrderMutationReceipt.id):
        rows.append((r.policy_id, r.response_status))
    return rows


def _plain(value: Any, order_ids: list[int], user_id: int) -> str:
    shown = _MOVING.sub("<때>", repr(value)).replace(str(user_id), "<사람>")
    for spot, order_id in enumerate(order_ids):
        shown = shown.replace(str(order_id), f"<주문{spot}>")
    return shown


# ── 뚫기 판정 ─────────────────────────────────────────────────────────

PAYLOADS = [
    None, "글자", {}, {"admin_override": False, "reason": "급함"}, {"admin_override": "true", "reason": "급함"},
    {"admin_override": 1, "reason": "급함"}, {"admin_override": {"1": True}}, {"admin_override": [1]},
    {"admin_override": (1,)}, {"admin_override": True}, {"admin_override": True, "reason": "  "},
    {"admin_override": True, "reason": " 급함 "}, {"admin_override": True, "override_reason": " 먼저 ", "reason": "뒤"},
    {"admin_override": True, "override_reason": " ", "reason": "뒤"}, {"emergency_override": True, "reason": "급함"},
]
PEOPLE = [
    None, SimpleNamespace(role="STAFF", id=3, name="직원"), SimpleNamespace(role=" admin ", id="7", name="관리자"),
    SimpleNamespace(role="ADMIN", id="번호 아님", name="", username="boss"), SimpleNamespace(role="ADMIN"),
]


def test_override_judgement(app: Any) -> None:
    seen = set()
    with app.test_request_context("/x"):
        for person, payload in itertools.product(PEOPLE, PAYLOADS):
            refused = new_override.admin_override_error(person, payload)
            assert _answer(refused) == _answer(old_override.admin_override_error(person, payload))
            seen.add(refused and refused[1])
            old, new = (m.resolve_admin_override(person, payload) for m in (old_override, new_override))
            assert (old and dataclasses.asdict(old)) == (new and dataclasses.asdict(new))
    assert seen == {None, 400, 403, 422}


EVENT_CASES = {
    "한 축": {"gates": ["HOLD_ACTIVE", " HOLD_ACTIVE ", "", None, "AS_ACTIVE"], "route": "quest.x", "axis": "MAIN",
             "from_value": "CS", "to_value": "COMPLETED"},
    "빈 게이트 일괄": {"gates": None, "route": "", "axis": "", "bulk": True},
}


@pytest.mark.parametrize("name", EVENT_CASES)
@pytest.mark.parametrize("known", [True, False])
def test_success_is_recorded(app: Any, trace: list[str], name: str, known: bool) -> None:
    kept = []
    for module in (old_override, new_override):
        user = _user()
        order = _order("DRAWING", drawing_status="REVISION_REQUESTED", drawing_request_status="REVISION_REQUESTED")
        order_id, user_id = order.id, user.id
        judged = module.AdminOverride("급한 납기", user_id if known else 0, "작업자", "ADMIN")
        trace.clear()
        assert module.record_admin_override_event(db_session, order, override=judged, **EVENT_CASES[name]) is None
        assert "COMMIT" not in trace
        db_session.commit()
        sql = list(trace)
        logs = [(log.user_id, log.action, log.message, repr(log.detail), log.target_type)
                for log in db_session.query(SecurityLog).filter_by(target_id=order_id)]
        assert len(logs) == 1
        kept.append((sql, _plain((logs, _records([order_id], user_id)), [order_id], user_id)))
    assert kept[0] == kept[1]
    assert "ADMIN_OVERRIDE_USED" in kept[0][1]


@pytest.mark.parametrize("order_id", [890_999, "890999", None, "번호 아님"])
def test_refusal_is_recorded(app: Any, trace: list[str], order_id: Any) -> None:
    kept = []
    for module in (old_override, new_override):
        user = _user("STAFF")
        user_id = user.id
        trace.clear()
        module.log_admin_override_denied(db_session, order_id=order_id, gate="ADMIN_ONLY", route="r", user=user)
        kept.append((list(trace), _plain(_records([], user_id), [], user_id)))
    assert kept[0] == kept[1]
    assert "ADMIN_OVERRIDE_DENIED" in kept[0][1]


def test_refusal_record_that_cannot_be_saved(caplog: pytest.LogCaptureFixture) -> None:
    kept = []
    for module in (old_override, new_override):
        calls: list[str] = []

        def broken() -> None:
            calls.append("commit")
            raise SQLAlchemyError("고장")

        db = SimpleNamespace(add=lambda row: calls.append(row.message), commit=broken,
                             rollback=lambda: calls.append("rollback"))
        caplog.clear()
        module.log_admin_override_denied(db, order_id=1, gate="G", route="r", user=None)
        kept.append((calls, [(r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records]))
    assert kept[0] == kept[1]
    assert kept[0][0][-2:] == ["commit", "rollback"]


# ── 확장 목표의 답 ────────────────────────────────────────────────────

def _both(app: Any, trace: list[str], caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, *,
          orders: list[Callable[[], Order]], bulk: bool, kind: str, to_code: str, punch: bool = True,
          data: dict | None = None, **more: Any) -> tuple[Any, str]:
    """같은 자료를 두 벌 만들어 옛것과 새것에 보내고 답 · 남은 것 · SQL · 기록 글을 견준다. (답, 남은 것)을 준다."""
    seen = []
    data = {"reason": " 급함 "} if data is None else data
    for judge, reply in ((old_override, old_reply), (new_override, new_reply)):
        user = _user()
        made = [make() for make in orders]
        ids, user_id = [o.id for o in made], user.id
        override = judge.AdminOverride("급한 납기", user_id, "작업자", "ADMIN") if punch else None
        sunk: list[Any] = []
        monkeypatch.setattr(reply, "invalidate_trash_caches", lambda source: trace.append(f"비우기 {source}"))
        asked = {"kind": kind, "to_code": to_code, "override": override, "data": data, "user": user,
                 "user_id": user_id, "audit_sink": lambda *a, **k: sunk.append((a, k)), **more}
        [o.status for o in made], user.role  # noqa: B018 — 커밋 뒤 다시 읽는 SQL 이 세는 데 끼지 않게 미리 읽는다
        trace.clear()
        caplog.clear()
        with app.test_request_context("/x", method="POST"), caplog.at_level(logging.WARNING):
            if bulk:
                got = reply.extended_bulk_response(db_session, made, **asked)
            else:
                got = reply.extended_single_response(db_session, made[0], **asked)
            answer = _answer(got)
        sql = list(trace)
        logs = [(r.getMessage(), bool(r.exc_info)) for r in caplog.records if r.name == reply.logger.name]
        db_session.rollback()
        seen.append((answer, _plain((answer, sunk, logs, _records(ids, user_id)), ids, user_id), sql))
        db_session.remove()
    assert seen[0][1] == seen[1][1]
    assert seen[0][2] == seen[1][2]
    return seen[0][0], seen[0][1]


CS_OPEN = {"quests": [{"stage": "CS", "status": "OPEN", "team_approvals": {"CS": False}}]}
SINGLE_CASES = {
    "사유 없음": ("MEASURE", {}, {"kind": "AS", "to_code": "AS", "data": {"reason": " "}}, 400),
    "뚫기 없이 AS": ("MEASURE", {}, {"kind": "AS", "to_code": "AS", "punch": False}, 400),
    "AS 로": ("MEASURE", {}, {"kind": "AS", "to_code": "AS"}, 200),
    "AS 완료로": ("CS", {}, {"kind": "AS", "to_code": "AS_COMPLETED"}, 200),
    "AS 판 번호 어긋남": ("CS", {}, {"kind": "AS", "to_code": "AS", "expected_version": 99}, 409),
    "지우기": ("MEASURE", {}, {"kind": "DELETE", "to_code": "DELETED"}, 200),
    "지우기 판 번호 어긋남": ("MEASURE", {}, {"kind": "DELETE", "to_code": "DELETED", "expected_version": 99}, 409),
    "이미 완료": ("COMPLETED", {}, {"kind": "MAIN", "to_code": "COMPLETED"}, 400),
    "뚫기 없이 완료": ("CS", {}, {"kind": "MAIN", "to_code": "COMPLETED", "punch": False}, 200),
    "뚫기 없이 완료 막힘": ("CS", CS_OPEN, {"kind": "MAIN", "to_code": "COMPLETED", "punch": False}, 409),
    "뚫고 완료": ("PRODUCTION", CS_OPEN, {"kind": "MAIN", "to_code": "COMPLETED", "route": "r.x"}, 200),
    "완료 판 번호 어긋남": ("CS", {}, {"kind": "MAIN", "to_code": "COMPLETED", "expected_version": 99}, 409),
}


@pytest.mark.parametrize("name", SINGLE_CASES)
def test_single(app: Any, trace: list[str], caplog: Any, monkeypatch: Any, name: str) -> None:
    stage, sd, asked, status = SINGLE_CASES[name]
    asked = {"expected_version": None, **asked}
    answer, kept = _both(app, trace, caplog, monkeypatch, orders=[lambda: _order(stage, **sd)], bulk=False, **asked)
    assert answer[1] == status, answer
    assert ("확장 목표 강제 변경 거부" in kept) == (status == 409 and asked["kind"] != "MAIN")


NONE_SKIPPED = {"skipped_same": [], "not_found": []}
BULK_CASES = {
    "사유 없음": (["MEASURE"], {"kind": "MAIN", "to_code": "COMPLETED", "data": {}}, 400),
    "뚫기 없이 지우기": (["MEASURE"], {"kind": "DELETE", "to_code": "DELETED", "punch": False}, 400),
    "지우기": (["MEASURE", "CS"], {"kind": "DELETE", "to_code": "DELETED", "skipped_same": [5], "not_found": [6],
                              "skipped_draft": [7]}, 200),
    "AS 로": (["MEASURE", "CS"], {"kind": "AS", "to_code": "AS", "skipped_as": [8], "route": "r.b"}, 200),
    "둘째가 지워져 있음": (["MEASURE", "DELETED"], {"kind": "DELETE", "to_code": "DELETED"}, 404),
    "뚫고 완료": (["PRODUCTION", "CS"], {"kind": "MAIN", "to_code": "COMPLETED"}, 200),
    "뚫기 없이 완료": (["CS"], {"kind": "MAIN", "to_code": "COMPLETED", "punch": False}, 200),
    "둘째가 막힘": (["CS", "PRODUCTION"], {"kind": "MAIN", "to_code": "COMPLETED", "punch": False}, 409),
    "빈 목록": ([], {"kind": "AS", "to_code": "AS"}, 200),
}


@pytest.mark.parametrize("name", BULK_CASES)
def test_bulk(app: Any, trace: list[str], caplog: Any, monkeypatch: Any, name: str) -> None:
    stages, asked, status = BULK_CASES[name]
    orders = [lambda stage=stage: _order(stage) for stage in stages]
    answer, kept = _both(app, trace, caplog, monkeypatch, orders=orders, bulk=True, **{**NONE_SKIPPED, **asked})
    assert answer[1] == status, answer
    assert ("일괄 확장 목표 강제 변경 거부" in kept) == (status == 404)


@pytest.mark.parametrize("bulk", [False, True])
def test_unknown_error_goes_up_after_rollback(monkeypatch: pytest.MonkeyPatch, bulk: bool) -> None:
    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("고장")

    asked = {"kind": "AS", "to_code": "AS", "override": SimpleNamespace(reason="급함"), "data": {"reason": "급함"},
             "user": None, "user_id": 1}
    for reply in (old_reply, new_reply):
        calls: list[str] = []
        db = SimpleNamespace(rollback=lambda: calls.append("rollback"), commit=lambda: calls.append("commit"))
        monkeypatch.setattr(reply, "run_extended_target", broken)
        with pytest.raises(RuntimeError, match="고장"):
            if bulk:
                reply.extended_bulk_response(db, [None], **asked, **NONE_SKIPPED)
            else:
                reply.extended_single_response(db, None, expected_version=None, **asked)
        assert calls == ["rollback"]


def test_blocked_completion_rolls_back_only_in_bulk(monkeypatch: pytest.MonkeyPatch) -> None:
    kept = []
    for reply in (old_reply, new_reply):
        calls: list[Any] = []
        db = SimpleNamespace(rollback=lambda: calls.append("rollback"), commit=lambda: calls.append("commit"))

        def blocked(*args: Any, **kwargs: Any) -> tuple[None, tuple[dict, int]]:
            calls.append((kwargs.get("bulk", False), kwargs["route"], kwargs["expected_version"]))
            return None, ({"x": 1}, 409)

        monkeypatch.setattr(reply, "complete_via_cs", blocked)
        monkeypatch.setattr(reply, "current_stage_for_order", lambda order: "CS")
        asked = {"kind": "MAIN", "to_code": "COMPLETED", "override": None, "data": {"reason": "급함"},
                 "user": None, "user_id": 1}
        answers = [reply.extended_single_response(db, None, expected_version=3, **asked),
                   reply.extended_bulk_response(db, [None, None], **asked, **NONE_SKIPPED)]
        kept.append((calls, answers))
    assert kept[0] == kept[1]
    assert kept[0][0] == [(False, "orders.stage_override", 3), (True, "orders.bulk_stage_override", None), "rollback"]


@pytest.mark.parametrize("raw", [None, "", ' "12" ', "12", "abc", '""'])
def test_if_match(raw: Any) -> None:
    assert new_reply.parse_if_match(raw) == old_reply.parse_if_match(raw)


# ── 저절로 생기는 할 일 ──────────────────────────────────────────────

def _tasks(order_id: int) -> list[Any]:
    """할 일의 줄들. 고친 시각이 언제 바뀌었는지는 여기서 견주지 않는다 — `trace` 의 UPDATE 문이 보여 준다."""
    db_session.expire_all()
    return [(t.title, t.status, t.owner_team, t.owner_user_id, t.due_date, repr(t.meta), bool(t.task_uuid), t.version,
             t.provenance, t.created_at is not None, t.updated_at is not None)
            for t in db_session.query(OrderTask).filter_by(order_id=order_id).order_by(OrderTask.id)]


ENSURE_STEPS = [
    ("k1", "새 할 일", "SALES", "2026-12-01", {"a": 1}), ("k1", "제목은 그대로", None, None, None),
    ("k1", "제목은 그대로", "CS", "2026-12-09", {"b": 2, "auto_key": "k1"}), ("k2", "둘째", None, None, "글자"),
]


def test_ensure_auto_task(app: Any, trace: list[str]) -> None:
    kept = []
    for module in (old_tasks, new_tasks):
        order_id = _order().id
        steps = []
        for auto_key, title, team, due, meta in ENSURE_STEPS:
            trace.clear()
            before = dict(meta) if isinstance(meta, dict) else meta
            got = module.ensure_auto_task(db_session, order_id, auto_key, title, team, due, meta)
            assert "COMMIT" not in trace
            db_session.commit()
            time.sleep(0.02)  # 시계 눈금이 넘어가야 다음에 고친 시각이 저장문에 늘 들어간다
            assert meta == before
            steps.append((got is None, list(trace), _tasks(order_id)))
        kept.append(steps)
    assert kept[0] == kept[1]
    assert [step[0] for step in kept[0]] == [True, False, False, True]
    assert [row[2] for row in kept[0][-1][2]] == ["CS", None]


def test_apply_auto_tasks(app: Any) -> None:
    kept = []
    urgent = {"workflow": {"stage": "MEASURE"}, "flags": {"urgent": True, "urgent_reason": "급함"},
              "schedule": {"measurement": {"date": "2026-12-26"}, "construction": {"date": "2026-12-28"}}}
    for module in (old_tasks, new_tasks):
        order_id = _order().id
        for sd in (urgent, urgent, None):
            module.apply_auto_tasks(db_session, order_id, sd)
            db_session.commit()
        kept.append([row[:-1] for row in _tasks(order_id)])
    assert kept[0] == kept[1]
    assert kept[0]
