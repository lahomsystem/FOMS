"""제작 단계 주소의 문지기 · AS 생산 완료 · 불량 처리 · 공장 완료 표시를 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

import inspect
from typing import Any, Callable

import pytest
from flask import g, jsonify
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.api.production import as_done as old_as
from foms.api.production import defects as old_defects
from foms.api.production import orders as old_orders
from foms.areas.production_steps.queries import factory_complete as new_factory
from foms.areas.production_steps.routes import as_done as new_as
from foms.areas.production_steps.routes import defects as new_defects
from foms.areas.production_steps.routes import orders_gates as new_gates
from foms.services.orders.revision import RevisionConflictError
from foms.services.production import factory_complete as old_factory
from models import Order, OrderEvent, User
from tests.support.production_part_claim_seed import make_order, make_user, patch_sd


def _broken(error: Exception) -> Callable[..., Any]:
    def work(*args: Any, **kwargs: Any) -> Any:
        raise error

    return work


def _reply(app, call: Callable[[], Any], user_id: int | None, **request: Any) -> tuple[int, Any]:
    with app.test_request_context("/", **request):
        g.current_user = db_session.get(User, user_id) if user_id else None
        response, status = call()
        return status, response.get_json()


@pytest.mark.parametrize("old_name, new_name", [
    ("_production_steps_edit_required", "production_steps_edit_required"),
    ("_production_change_ack_required", "production_change_ack_required"),
])
def test_gate_without_login_answers_like_old_code(old_name: str, new_name: str, app) -> None:
    view = lambda: (jsonify({}), 200)  # noqa: E731
    old = _reply(app, getattr(old_orders, old_name)(view), None)
    new = _reply(app, getattr(new_gates, new_name)(view), None)
    assert new == old
    assert old[0] == 401


def test_refused_as_done_answers_like_old_code(app, monkeypatch) -> None:
    user_id, replies = make_user("김철수", lead=True).id, []
    for module in (old_as, new_as):
        monkeypatch.setattr(module, "is_as_status", lambda order: True)
        monkeypatch.setattr(module, "set_as_production_done", _broken(RevisionConflictError({1: 2})))
        view = inspect.unwrap(module.api_production_as_done)
        order_id = make_order().id
        replies.append(_reply(app, lambda v=view, o=order_id: v(o), user_id, method="POST", json={"done": True}))
    assert replies[1] == replies[0]
    assert replies[0][0] == 409


def test_failed_defect_resolve_answers_like_old_code(app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECTS", "1")
    user_id, replies = make_user("김철수", lead=True).id, []
    for module in (old_defects, new_defects):
        monkeypatch.setattr(module, "board_on", lambda: True)
        monkeypatch.setattr(module, "_locked_line" if module is old_defects else "lock_defect",
                            _broken(SQLAlchemyError("x")))
        view = inspect.unwrap(module.api_production_defect_resolve)
        replies.append(_reply(app, lambda v=view: v(1, 1), user_id, method="POST", json={"done": True}))
    assert replies[1] == replies[0]
    assert replies[0][0] == 500


def _without_times(value: Any) -> Any:
    """저장한 시각과 주문 번호처럼 두 번 실행하면 달라지는 값을 뺀다."""
    if isinstance(value, dict):
        return {k: _without_times(v) for k, v in value.items()
                if k not in {"at", "order_id", "id", "keys"} and not k.endswith("_at")}
    if isinstance(value, list):
        return [_without_times(v) for v in value]
    return value


def _mark(app, writer: Callable[..., Any], user_id: int, done: bool, choice: str | None = None) -> dict[str, Any]:
    """보류 중인 새 주문 하나에 공장 완료를 쓰고 답 · 저장 · 이벤트 · 감사를 모은다.

    ``choice`` 는 보류한 채 넘길지 풀고 넘길지 직원이 고른 값이다.
    """
    order_id = make_order().id
    patch_sd(order_id, hold={"active": True, "reason": "자재 대기"})
    audits: list[Any] = []
    with app.test_request_context("/", method="POST", json={"hold_choice": choice}):
        user = g.current_user = db_session.get(User, user_id)
        order = db_session.get(Order, order_id)
        answer = writer(db_session, order, user, 1, done, {"done": done}, None,
                        lambda _o, action, uid, **kw: audits.append((action, uid, kw)))
        answer = answer[0] if isinstance(answer, tuple) else answer
        body = answer.get_json() if hasattr(answer, "get_json") else answer
    db_session.expire_all()
    events = db_session.query(OrderEvent).filter(OrderEvent.order_id == order_id).order_by(OrderEvent.id).all()
    saved = db_session.get(Order, order_id)
    return {"body": _without_times(body), "audits": _without_times(audits),
            "stored": [saved.status, *(_without_times(saved.structured_data.get(key)) for key in ("production", "workflow"))],
            "events": [(e.event_type, _without_times(e.payload)) for e in events]}


@pytest.mark.parametrize("done", [True, False])
def test_factory_mark_on_held_order_matches_old_code(done: bool, app) -> None:
    user_id = make_user("김철수", lead=True).id
    old = _mark(app, old_factory._write_mark, user_id, done)
    new = _mark(app, new_factory.write_mark, user_id, done)
    for side in (old, new):
        side["body"] = _strip_order_ids(side["body"])
    assert new == old


@pytest.mark.parametrize("choice, kinds", [
    (None, 0), ("모름", 0), ("keep", 2), ("release", 2),
])
def test_factory_mark_asks_about_the_hold_like_old_code(choice: str | None, kinds: int, app, monkeypatch) -> None:
    """주문 보류 기능을 켜면 어떻게 할지 고르기 전에는 아무것도 쓰지 않는다."""
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
    user_id = make_user("김철수", lead=True).id
    old, new = (_mark(app, writer, user_id, True, choice) for writer in (old_factory._write_mark, new_factory.write_mark))
    for side in (old, new):
        side["body"] = _strip_order_ids(side["body"])
    assert new == old
    assert len(old["events"]) == kinds


def _strip_order_ids(body: Any) -> Any:
    if isinstance(body, dict):
        return {k: _strip_order_ids(v) for k, v in body.items() if k not in {"order", "new_version", "version"}}
    return body
