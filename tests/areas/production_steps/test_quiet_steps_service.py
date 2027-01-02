"""자동 넘김 · 바뀐 것 확인 · 보류 · 완료 취소에서 드물게 타는 갈래를 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

import copy
import inspect
from types import SimpleNamespace
from typing import Any, Callable

import pytest
from flask import g, session
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.api.production import orders as old_orders
from foms.areas.production_steps.routes import change_ack as new_ack_route
from foms.areas.production_steps.service import auto_advance as new_auto
from foms.areas.production_steps.service import change_ack as new_ack
from foms.areas.production_steps.service import hold as new_hold
from foms.areas.production_steps.service import order_changes as new_changes
from foms.services.production import auto_advance as old_auto
from models import Order, OrderEvent, User
from tests.support.production_part_claim_seed import make_order, make_user


@pytest.mark.parametrize("wait, ready", [(True, False), (True, True), (False, False)])
def test_split_order_reopened_in_factory_matches_old_code(wait: bool, ready: bool, monkeypatch) -> None:
    """날짜 표시가 다 있어도 공장이 다시 만드는 중이면 넘기지 않는다."""
    replies = []
    for module in (old_auto, new_auto):
        for name, value in (("skip_reason", None), ("blocked", None), ("blocked_entries", []),
                            ("remaining_groups", []), ("complete_blocked", False),
                            ("wait_for_factory", wait), ("complete_ready", ready), ("_transition", "옮김")):
            monkeypatch.setattr(module, name, lambda *a, value=value, **k: value)
        notes: list[str] = []
        outcome = module._advance_split(
            None, SimpleNamespace(structured_data={}), None, [SimpleNamespace(day="2027-01-01", need_keys=())],
            None, batch="b", limit="2027-01-02", notes=notes)
        replies.append((outcome, notes))
    assert replies[1] == replies[0]


def _events(order_id: int) -> list[str]:
    db_session.expire_all()
    rows = db_session.query(OrderEvent).filter(OrderEvent.order_id == order_id).order_by(OrderEvent.id).all()
    return [row.event_type for row in rows]


def _ack(app, view: Callable[[int], Any], user_id: int) -> tuple[Any, list[str]]:
    order_id = make_order().id
    before = _events(order_id)
    with app.test_request_context("/", method="POST", json={"idempotency_key": f"ack-{order_id}"}):
        session["user_id"] = user_id
        g.current_user = db_session.get(User, user_id)
        body = view(order_id).get_json()
    body["data"].pop("order_id")
    return body, _events(order_id)[len(before):]


def test_same_key_acknowledged_twice_at_once_matches_old_code(app, monkeypatch) -> None:
    user_id = make_user("김철수", lead=True).id

    def duplicated(*args: Any, **kwargs: Any) -> None:
        raise IntegrityError("insert", {}, Exception("duplicate"))

    monkeypatch.setattr(old_orders, "_record_immutable_ack_receipt", duplicated)
    monkeypatch.setattr(new_ack, "record_immutable_ack_receipt", duplicated)
    old = _ack(app, inspect.unwrap(old_orders.api_production_change_ack), user_id)
    new = _ack(app, inspect.unwrap(new_ack_route.api_production_change_ack), user_id)
    assert new == old
    assert old[1] == []


@pytest.mark.parametrize("active, reason", [(True, "자재 대기"), (False, "")])
def test_replayed_hold_without_stored_mark_matches_old_code(active: bool, reason: str, app, monkeypatch) -> None:
    user_id, order_id = make_user("김철수", lead=True).id, make_order().id
    monkeypatch.setattr(old_orders, "asks_before_moving", lambda: False)
    monkeypatch.setattr(old_orders, "transition_order", lambda *a, **k: SimpleNamespace(replayed=True))
    monkeypatch.setattr(new_hold, "audit_production", lambda *a, **k: None)
    with app.test_request_context("/", method="POST"):
        session["user_id"] = user_id
        user, order = db_session.get(User, user_id), db_session.get(Order, order_id)
        old, replayed = old_orders._change_hold(db_session, order, user, active, reason, {})
        new = new_hold.record_hold(db_session, order, user, active, reason, True, None)
    assert replayed is True
    assert new == old


def _without_times(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _without_times(v) for k, v in value.items()
                if k not in {"at", "id", "run_id", "current_run_id"} and not k.endswith("_at")}
    if isinstance(value, list):
        return [_without_times(v) for v in value]
    return value


def _odd_order(production: Any) -> int:
    order = db_session.get(Order, make_order().id)
    sd = copy.deepcopy(order.structured_data)
    sd["production"] = production
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return order.id


@pytest.mark.parametrize("production", ["이상한 값", None, {}])
def test_picked_uncomplete_on_broken_doc_matches_old_code(production: Any, app, monkeypatch) -> None:
    user_id = make_user("김철수", lead=True).id
    pick = SimpleNamespace(numbers=[1], keys=["d1"], factories=[])
    results = []
    for module, apply, audit in (
        (old_orders, old_orders._apply_uncomplete_side_effects, "_audit_production"),
        (new_changes, new_changes.apply_uncomplete_side_effects, "audit_production"),
    ):
        seen: list[Any] = []
        monkeypatch.setattr(module, "apply_uncomplete_pick", lambda db, o, sd, p, u: seen.append(sd["production"].copy()))
        monkeypatch.setattr(module, audit, lambda o, action, uid, **kw: seen.append((action, kw)))
        order_id = _odd_order(production)
        with app.test_request_context("/", method="POST"):
            order = db_session.get(Order, order_id)
            apply(db_session, order, db_session.get(User, user_id), user_id, None, pick=pick)
            db_session.commit()
        db_session.expire_all()
        stored = db_session.get(Order, order_id).structured_data
        results.append((_without_times(stored.get("production")), _without_times(seen), _events(order_id)))
    assert results[1] == results[0]
