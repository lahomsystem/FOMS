"""단계를 건너뛰어 바꾸는 주소 둘이 옛 코드와 같은지, 같은 자료를 두 벌 만들어 나란히 보내 본다."""

from __future__ import annotations

import datetime
import inspect
import itertools
import logging
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import g, session
from sqlalchemy import event

from db import db_session
from foms.api.orders import stage_override as old_service
from foms.api.orders import stage_override_targets as old_targets
from foms.api.orders import status as old_status
from foms.areas.order_stage.routes import override as new_views
from foms.areas.order_stage.routes import status as new_status_views
from foms.areas.order_stage.service import override as new_service
from foms.areas.order_stage.service import override_targets as new_targets
from foms.services.orders.as_cycle_service import ASCycleError
from foms.services.orders.revision import RevisionError
from models import Order, OrderEvent, OrderMutationReceipt, OrderTask, SecurityLog, User
from tests.support.item_construction_seed import seed_sd
from tests.support.new_names import name_in

ORDER_IDS = itertools.count(910_001)
USERS = itertools.count(810_001)
MISSING = 919_999
#: 돌릴 때마다 달라지는 값(고유 번호 · 시각 · 지문).
_MOVING = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{64}|[0-9a-f]{32}"
    r"|\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d[^\"',}]*|datetime\.datetime\([^)]*\)")
#: 답에만 나오는, 돌릴 때마다 달라지는 영수증 번호.
_RECEIPT = re.compile(r'"mutation_receipt": ?"[^"]+"')
_SWITCH_READ = ("SELECT system_settings.setting_value FROM system_settings"
                " WHERE system_settings.setting_key = ?")

SINGLE, BULK = "orders.api_order_stage_override", "orders.api_bulk_stage_override"
CS_OPEN = {"quests": [{"stage": "CS", "status": "OPEN", "team_approvals": {"CS": False}}]}


def _user(role: str = "ADMIN") -> User:
    n = next(USERS)
    user = User(id=n, username=f"same-t2b-{n}", password="x", name="작업자", role=role, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _order(stage: str = "MEASURE", *, status: str | None = None, gone: bool = False, **sd: Any) -> Order:
    order = Order(id=next(ORDER_IDS), received_date="2026-01-01", customer_name="손님", phone="010-0000-0000",
                  address="서울", product="장", status=status or stage, erp_stage_code=stage, is_erp_order=True,
                  deleted_at=datetime.datetime(2026, 1, 2) if gone else None,
                  structured_data={"workflow": {"stage": stage}, **sd})
    db_session.add(order)
    db_session.commit()
    return order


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
    """주문 · 사건 · 할 일 · 접근 기록 · 영수증에 남은 것."""
    db_session.expire_all()
    rows: list[Any] = []
    for order_id in order_ids:
        order = db_session.get(Order, order_id)
        rows.append((order.status, order.original_status, order.erp_stage_code, order.structured_data,
                     order.mutation_version, order.deleted_at is None))
        for e in db_session.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id):
            rows.append((e.event_type, repr(e.payload), e.created_by_user_id))
        for task in db_session.query(OrderTask).filter_by(order_id=order_id).order_by(OrderTask.id):
            rows.append((task.title, task.status, task.owner_team, repr(task.meta)))
    for log in db_session.query(SecurityLog).filter_by(user_id=user_id).order_by(SecurityLog.id):
        rows.append((log.action, log.message, repr(log.detail), log.target_type, log.target_id))
    for r in db_session.query(OrderMutationReceipt).filter_by(actor_user_id=user_id).order_by(OrderMutationReceipt.id):
        rows.append((r.policy_id, r.response_status, repr(r.response_body)))
    return rows


def _plain(value: Any, order_ids: list[int], user_id: int) -> str:
    shown = _RECEIPT.sub("<영수증>", _MOVING.sub("<때>", repr(value))).replace(str(user_id), "<사람>")
    for spot, order_id in enumerate(order_ids):
        shown = shown.replace(str(order_id), f"<주문{spot}>")
    return shown


def _without_switch_read(trace: list[str]) -> list[str]:
    """스위치 값을 읽고 닫는 두 줄을 뺀다. 잠깐 기억해 두고 쓰는 값이라 읽는 때가 들쭉날쭉하다."""
    kept: list[str] = []
    lines = iter(trace)
    for line in lines:
        if line == _SWITCH_READ:
            assert next(lines) == "ROLLBACK"
        else:
            kept.append(line)
    return kept


def _same(app: Any, trace: list[str], caplog: pytest.LogCaptureFixture, views: tuple[Callable, Callable],
          orders: list[Callable[[], Order]], *, body: Any = None, role: str | None = "ADMIN",
          headers: dict[str, str] | None = None, raw: str | None = None, single: bool = True,
          extra_ids: tuple[int, ...] = (), order_id: int | None = None) -> tuple[int, dict, str]:
    """옛 주소와 새 주소에 같은 것을 보내 답 · 남은 것 · SQL · 기록 글을 견준다. (번호, 본문, 남은 것)을 준다."""
    seen: list[Any] = []
    for view in views:
        user = _user(role or "ADMIN")
        ids, user_id = [make().id for make in orders], user.id
        sent = body
        if isinstance(body, dict) and not single:
            sent = {"order_ids": [*ids, *extra_ids], **body}
        db_session.remove()
        asked: dict[str, Any] = {"data": raw, "content_type": "application/json"} if raw is not None else {"json": sent}
        with app.test_request_context("/x", method="POST", headers=headers, **asked), caplog.at_level(logging.WARNING):
            session["user_id"] = user_id if role else None
            g.current_user = db_session.get(User, user_id)
            view = view if role else inspect.unwrap(view)  # 로그인 문지기를 지나온 뒤 사람이 없는 때를 본다
            trace.clear()
            caplog.clear()
            try:
                got = app.make_response(view(ids[0] if order_id is None else order_id) if single else view())
                answer = (got.status_code, got.get_data(as_text=True), sorted(got.headers.items()))
                parsed = got.get_json(silent=True) or {}
            except (AttributeError, RuntimeError) as error:
                answer, parsed = (0, repr(error), []), {}
        sql = _without_switch_read(trace)
        logs = [(r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records]
        db_session.rollback()
        answer = (answer[0], answer[1], [(k, v) for k, v in answer[2] if k != "Content-Length"])
        seen.append((_plain((answer, logs, _records(ids, user_id)), ids, user_id), sql, answer[0], parsed))
        db_session.remove()
    assert seen[0][0] == seen[1][0]
    assert seen[0][1] == seen[1][1]
    return seen[1][2], seen[1][3], seen[1][0]


@pytest.fixture
def send(app: Any, trace: list[str], caplog: pytest.LogCaptureFixture) -> Callable[..., tuple[int, dict, str]]:
    def go(orders: list[Callable[[], Order]], *, single: bool = True, **more: Any) -> tuple[int, dict, str]:
        name, new = ((SINGLE, new_views.api_order_stage_override) if single
                     else (BULK, new_views.api_bulk_stage_override))
        return _same(app, trace, caplog, (app.view_functions[name], new), orders, single=single, **more)
    return go


def _ask(to_stage: Any, **more: Any) -> dict[str, Any]:
    return {"confirm": True, "to_stage": to_stage, "reason": " 급함 ", **more}


PUNCH = {"admin_override": True, "override_reason": "급한 납기"}
HOLD = {"workflow": {"stage": "MEASURE", "hold": {"active": True, "reason": "시험"}}}

# ── 한 건 ─────────────────────────────────────────────────────────────

STAGES = ["RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED"]


@pytest.mark.parametrize("start", ["RECEIVED", "DRAWING", "CONSTRUCTION", "COMPLETED"])
@pytest.mark.parametrize("target", STAGES)
def test_single_each_stage(send: Any, start: str, target: str) -> None:
    drawing = {"drawing_status": "REVISION_REQUESTED", "drawing_request_status": "REVISION_REQUESTED"}
    status, body, kept = send([lambda: _order(start, **drawing)], body=_ask(target, **PUNCH))
    assert status == (400 if start == target else 200), body
    if status == 200:
        assert body["data"]["to"] == target
        assert ("Cache-Control" in kept) == (target != "COMPLETED")


SINGLE_CASES: dict[str, tuple[Callable[[], Order], dict[str, Any], int]] = {
    "로그인 안 함": (_order, {"body": _ask("DRAWING"), "role": None}, 401),
    "권한 없음": (_order, {"body": _ask("DRAWING"), "role": "STAFF"}, 403),
    "권한 없음이 본문보다 먼저": (_order, {"raw": "{깨짐", "role": "STAFF"}, 403),
    "매니저": (_order, {"body": _ask("DRAWING"), "role": "MANAGER"}, 200),
    "깨진 본문": (_order, {"raw": "{깨짐"}, 400),
    "목록 본문": (_order, {"raw": "[1]"}, 500),
    "확인 표시 없음": (_order, {"body": {"to_stage": "DRAWING", "reason": "급함"}}, 400),
    "사유 없음": (_order, {"body": _ask("DRAWING", reason=" ")}, 400),
    "같은 단계": (_order, {"body": _ask("MEASURE")}, 400),
    "모르는 단계": (_order, {"body": _ask("없는 단계")}, 400),
    "한글 단계 이름": (_order, {"body": _ask("도면")}, 200),
    "매니저가 뚫기": (_order, {"body": _ask("DRAWING", **PUNCH), "role": "MANAGER"}, 403),
    "뚫기 사유 없음": (_order, {"body": _ask("DRAWING", admin_override=True, reason="")}, 422),
    "뚫기 표시가 글자": (_order, {"body": _ask("DRAWING", admin_override="true")}, 200),
    "판 번호 읽을 수 없음": (_order, {"body": _ask("DRAWING"), "headers": {"If-Match": "글자"}}, 400),
    "판 번호가 주문 찾기보다 먼저": (_order, {"body": _ask("DRAWING"), "headers": {"If-Match": "글자"},
                                "order_id": MISSING}, 400),
    "판 번호 다름": (_order, {"body": _ask("DRAWING"), "headers": {"If-Match": "99"}}, 409),
    "판 번호 다름 AS": (_order, {"body": _ask("AS", **PUNCH), "headers": {"If-Match": "99"}}, 409),
    "없는 주문": (_order, {"body": _ask("DRAWING"), "order_id": MISSING}, 404),
    "지운 주문": (lambda: _order(gone=True), {"body": _ask("DRAWING")}, 404),
    "지운 상태 글": (lambda: _order(status="DELETED"), {"body": _ask("DRAWING")}, 404),
    "초안": (lambda: _order(status="DRAFT"), {"body": _ask("DRAWING", **PUNCH)}, 409),
    "초안이 단계 이름보다 먼저": (lambda: _order(status="DRAFT"), {"body": _ask("없는 단계")}, 409),
    "보류 중": (lambda: _order(**HOLD), {"body": _ask("CONFIRM")}, 200),
    "AS 표시 남김": (lambda: _order("CS", status="AS_RECEIVED"), {"body": _ask("DRAWING")}, 200),
    "물류 표시": (lambda: _order("PRODUCTION", status="SHIPPED_PENDING"), {"body": _ask("CONSTRUCTION")}, 200),
    "뚫기 없이 AS": (_order, {"body": _ask("AS")}, 400),
    "AS 접수로": (_order, {"body": _ask("AS_RECEIVED", **PUNCH)}, 200),
    "AS 로": (_order, {"body": _ask("AS", **PUNCH)}, 200),
    "AS 완료로": (lambda: _order("CS"), {"body": _ask("AS_COMPLETED", **PUNCH)}, 200),
    "AS 접수에서 처리 중": (lambda: _order("CS", status="AS_RECEIVED"), {"body": _ask("AS", **PUNCH)}, None),
    "같은 AS": (lambda: _order("CS", status="AS_RECEIVED"), {"body": _ask("AS_RECEIVED", **PUNCH)}, 400),
    "길 없는 AS": (lambda: _order("CS", status="AS"), {"body": _ask("AS_RECEIVED", **PUNCH)}, 409),
    "지우기": (_order, {"body": _ask("DELETED", **PUNCH)}, 200),
    "뚫기 없이 지우기": (_order, {"body": _ask("DELETED")}, 400),
    "뚫기 없이 완료": (lambda: _order("CS"), {"body": _ask("COMPLETED")}, 200),
    "완료 막힘": (lambda: _order("CS", **CS_OPEN), {"body": _ask("COMPLETED")}, 409),
    "뚫고 완료": (lambda: _order("CS", **CS_OPEN), {"body": _ask("COMPLETED", **PUNCH)}, 200),
}


@pytest.mark.parametrize("name", SINGLE_CASES)
def test_single(send: Any, name: str) -> None:
    make, asked, status = SINGLE_CASES[name]
    got, body, kept = send([make], **asked)
    if status is not None:
        assert got == status, body
    assert ("ADMIN_OVERRIDE_DENIED" in kept) == (name in ("매니저가 뚫기", "뚫기 사유 없음"))
    if name == "완료 막힘":
        assert "관리자" in body["message"]


@pytest.mark.parametrize("target", ["CS", "COMPLETED"])
@pytest.mark.parametrize("kind", ["partial", "plain"])
@pytest.mark.parametrize("close", [None, False, "true", True])
@pytest.mark.parametrize("single", [True, False])
def test_unfinished_items(send: Any, target: str, kind: str, close: Any, single: bool) -> None:
    def make() -> Order:
        return _order("CONSTRUCTION", **seed_sd("CONSTRUCTION", kind))

    got, body, _ = send([make] if single else [make, make], single=single,
                        body=_ask(target, close_remaining_items=close, **PUNCH))
    assert (got == 409) == (kind == "partial" and close is not True), body
    if got == 409:
        assert body["code"] == "ITEMS_CONSTRUCTION_OPEN"


@pytest.mark.parametrize("target", ["CS", "COMPLETED"])
@pytest.mark.parametrize("single", [True, False])
def test_unfinished_items_found_late(send: Any, monkeypatch: Any, target: str, single: bool) -> None:
    """먼저 훑을 때는 없던 남은 제품이 주문을 잠근 뒤에 나와도 막는다. 여러 건이면 어느 주문인지 알린다."""
    for module in (old_service, new_service):
        monkeypatch.setattr(module, "items_gate_blocks", lambda *a, **k: False)
    got, body, kept = send([lambda: _order("CONSTRUCTION", **seed_sd("CONSTRUCTION", "partial"))], single=single,
                           body=_ask(target, **PUNCH))
    assert got == 409 and body["message"].startswith("#") == (not single)
    assert "'CONSTRUCTION'" in kept


@pytest.mark.parametrize("single", [True, False])
def test_what_is_handed_over(app: Any, monkeypatch: Any, single: bool) -> None:
    """같은 요청인지 가리는 지문과 도면 표시를 푸는 사람 이름까지 같다."""
    handed: dict[Any, list[Any]] = {old_service: [], new_service: []}

    def spy(module: Any, name: str, pick: Callable[..., Any]) -> None:
        real = getattr(module, name)

        def watched(*args: Any, **kwargs: Any) -> Any:
            handed[module].append((name, pick(kwargs)))
            return real(*args, **kwargs)
        monkeypatch.setattr(module, name, watched)

    for module in handed:
        spy(module, "execute_order_mutation", lambda k: (k["policy_id"], k["scope_hash"], k["request_hash"]))
        spy(module, "release_on_stage_exit", lambda k: (k["from_stage"], k["to_stage"], k["by_name"]))
    ids, user_id = [_order().id, _order().id], _user().id
    views = ((app.view_functions[SINGLE], new_views.api_order_stage_override) if single
             else (app.view_functions[BULK], new_views.api_bulk_stage_override))
    for view in views:  # 지문에 주문 번호가 들어가므로 두 쪽이 같은 주문을 옮긴다
        with app.test_request_context("/x", method="POST", json=_ask("DRAWING", order_ids=ids[::-1])):
            session["user_id"], g.current_user = user_id, db_session.get(User, user_id)
            assert app.make_response(view(ids[0]) if single else view()).status_code == 200
        for order in db_session.query(Order).filter(Order.id.in_(ids)):
            order.status = order.erp_stage_code = "MEASURE"
            order.structured_data = {"workflow": {"stage": "MEASURE"}}
        db_session.commit()
    assert handed[old_service] == handed[new_service]
    assert [name for name, _ in handed[new_service]].count("release_on_stage_exit") == (1 if single else 2)


def test_single_breaks_midway(app: Any, send: Any, trace: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """옮기다 고장 나면 되감고 그 글을 500 으로 답한다."""
    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("고장")

    for module in (old_service, new_service):
        monkeypatch.setattr(module, name_in(module, "_audit_stage_override_status"), broken)
    real = app.logger.error

    def noted(*args: Any, **kwargs: Any) -> None:
        trace.append("고장 기록")
        real(*args, **kwargs)

    monkeypatch.setattr(app.logger, "error", noted)
    got, body, kept = send([_order], body=_ask("DRAWING"))
    assert trace[trace.index("고장 기록") - 1] == "ROLLBACK"
    assert got == 500 and body["error"] == "단계를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요."
    assert "stage_override 실패: 고장" in kept and "'MEASURE'" in kept
    got, _, kept = send([_order], single=False, body=_ask("DRAWING"))
    assert got == 0 and "RuntimeError" in kept


# ── 여러 건 ───────────────────────────────────────────────────────────

BULK_CASES: dict[str, tuple[list[Callable[[], Order]], dict[str, Any], int]] = {
    "로그인 안 함": ([_order], {"body": _ask("DRAWING"), "role": None}, 401),
    "권한 없음": ([_order], {"raw": "{깨짐", "role": "STAFF"}, 403),
    "깨진 본문": ([_order], {"raw": "{깨짐"}, 400),
    "목록 본문": ([_order], {"raw": "[1]"}, 0),
    "확인 표시 없음": ([_order], {"body": {"to_stage": "DRAWING"}}, 400),
    "매니저가 뚫기": ([_order], {"body": _ask("DRAWING", **PUNCH), "role": "MANAGER"}, 403),
    "모르는 단계가 번호보다 먼저": ([_order], {"body": _ask("없는 단계", order_ids=[])}, 400),
    "번호 없음": ([_order], {"body": _ask("DRAWING", order_ids=[])}, 400),
    "번호가 목록이 아님": ([_order], {"body": _ask("DRAWING", order_ids="1")}, 400),
    "번호가 이상함": ([_order], {"body": _ask("DRAWING", order_ids=[None, "글자", 0, -3])}, 400),
    "너무 많음": ([_order], {"body": _ask("DRAWING", order_ids=list(range(920_001, 921_200)))}, 400),
    "없는 주문만": ([_order], {"body": _ask("DRAWING", order_ids=[MISSING])}, 404),
    "지운 주문만": ([lambda: _order(gone=True), lambda: _order(status="DELETED")], {"body": _ask("DRAWING")}, 404),
    "초안만": ([lambda: _order(status="DRAFT")], {"body": _ask("DRAWING")}, 409),
    "같은 단계만": ([_order, _order], {"body": _ask("MEASURE")}, 400),
    "같은 단계와 없는 주문": ([_order], {"body": _ask("MEASURE"), "extra_ids": (MISSING,)}, 404),
    "AS 만": ([lambda: _order("CS", status="AS")], {"body": _ask("DRAWING")}, 400),
    "사유 없음": ([_order, _order], {"body": _ask("DRAWING", reason=" ")}, 400),
    "골고루": ([lambda: _order("CONFIRM"), _order, lambda: _order("DRAWING"), lambda: _order("CS", status="AS"),
             lambda: _order(status="DRAFT"), lambda: _order(gone=True)],
            {"body": _ask("DRAWING"), "extra_ids": (MISSING, MISSING)}, 200),
    "AS 도 함께": ([lambda: _order("CS", status="AS"), _order], {"body": _ask("DRAWING", include_as=True)}, 200),
    "AS 함께 표시 이상": ([lambda: _order("CS", status="AS"), _order], {"body": _ask("DRAWING", include_as=1)}, 200),
    "물류 표시": ([lambda: _order("PRODUCTION", status="SHIPPED_PENDING"), _order], {"body": _ask("CONSTRUCTION")}, 200),
    "AS 로": ([_order, lambda: _order("CS")], {"body": _ask("AS", **PUNCH)}, 200),
    "뚫기 없이 AS": ([_order], {"body": _ask("AS")}, 400),
    "길 없는 AS 섞임": ([_order, lambda: _order("CS", status="AS")], {"body": _ask("AS_RECEIVED", **PUNCH)}, 409),
    "지우기": ([_order, lambda: _order("CS")], {"body": _ask("DELETED", **PUNCH)}, 200),
    "완료": ([lambda: _order("CS"), lambda: _order(status="DRAFT")], {"body": _ask("COMPLETED")}, 200),
    "완료 막힘": ([lambda: _order("CS"), lambda: _order("CS", **CS_OPEN)], {"body": _ask("COMPLETED")}, 409),
    "뚫고 완료": ([lambda: _order("CS"), lambda: _order("PRODUCTION", **CS_OPEN)],
              {"body": _ask("COMPLETED", **PUNCH)}, 200),
}


@pytest.mark.parametrize("name", BULK_CASES)
def test_bulk(send: Any, name: str) -> None:
    orders, asked, status = BULK_CASES[name]
    got, body, _ = send(orders, single=False, **asked)
    assert got == status, body
    if name == "골고루":
        data = body["data"]
        assert data["updated"] == 2 and "warning" in data
        assert set(data["results"][0]).isdisjoint({"order", "status"})
        assert [len(data[k]) for k in ("skipped_same", "skipped_as", "skipped_draft")] == [1, 1, 1]
        assert MISSING in data["not_found"]


# ── 거절 답을 만드는 함수와 옛 상태 바꾸기의 거절 ─────────────────────

@pytest.mark.parametrize("name", ["제 거절", "AS 거절", "판 거절", "모르는 것"])
def test_exceptions_become_answers(app: Any, name: str) -> None:
    shown = []
    for module in (old_targets, new_targets):
        error = {"제 거절": module.OverrideTargetError("막힘", status=409, code="AS_NO_PATH"),
                 "AS 거절": ASCycleError("AS 막힘"), "판 거절": RevisionError("판이 다름"),
                 "모르는 것": KeyError("x")}[name]
        with app.test_request_context("/x"):
            answer = module.map_target_exception(error)
            shown.append(answer and app.make_response(answer).get_data() + str(answer[1]).encode())
    assert shown[0] == shown[1]
    assert (shown[1] is None) == (name == "모르는 것")


@pytest.mark.parametrize("bulk", [False, True])
@pytest.mark.parametrize("punch", [PUNCH, {"admin_override": True}, {"admin_override": {}}])
def test_plain_status_refuses_punch(app: Any, trace: list[str], caplog: Any, bulk: bool, punch: dict) -> None:
    """단계 바꾸기 주소도 뚫을 수 없는 사람에게 같은 답과 기록을 준다."""
    if bulk:
        views = (lambda: old_status.bulk_update_order_status_response(get_today_kst_func=datetime.date.today),
                 inspect.unwrap(new_status_views.bulk_update_order_status))
    else:
        views = tuple(lambda order_id, m=m: _status_of(m) for m in (old_status, new_status_views))
    seen = _status_both(app, trace, caplog, views, bulk, punch)
    assert seen[0] in (400, 403, 422) and "ADMIN_OVERRIDE_DENIED" in seen[2]


def _status_of(module: Any) -> Any:
    if module is new_status_views:  # 새 주소는 답을 스스로 응답으로 바꾼다
        return inspect.unwrap(module.update_order_status)()
    return module.update_order_status_response(get_today_kst_func=datetime.date.today)


def _status_both(app: Any, trace: list[str], caplog: Any, views: Any, bulk: bool, punch: dict) -> Any:
    made = _order().id
    body = {"order_id": made, "status": "DRAWING", **punch}
    return _same(app, trace, caplog, views, [_order], single=not bulk, body=body, role="MANAGER")
