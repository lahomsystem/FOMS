"""보류 주소가 함께 쓰는 주문 찾기와 답."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Optional

from flask import Response, jsonify, request

from foms.core.answers import done, refused
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from foms.services.auth.partner_scope import partner_can_read_order
from foms.services.order_hold.access import enabled
from foms.services.order_hold.commands import keep_waiting, put_on_hold, release
from foms.services.order_hold.schemas import (
    HoldChanged,
    HoldInputError,
    HoldRefused,
    read_hold_ask,
    read_release_ask,
    read_wait_ask,
)
from foms.services.order_hold.settle import Actor
from foms.services.order_hold.view import show_dialog
from foms.services.orders.construction_schedule import ScheduleInputError, ScheduleWrite, finalize_schedule_notifications
from foms.services.orders.order_transition_service import TransitionError
from models import Order

Answer = Response | tuple[Response, int]
Command = Callable[[Any, int, Actor, dict[str, Any]], Optional[list[ScheduleWrite]]]
_CHANGED = "다른 사람이 먼저 주문을 바꿨습니다. 최신 내용을 확인한 뒤 다시 해 주세요."


def _find(db: Any, order_id: int, actor: Actor) -> Optional[Order]:
    """볼 수 있는 주문. 스위치를 껐거나 다른 회사 주문이면 없는 것으로 친다."""
    if not enabled():
        return None
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).populate_existing().first()
    return order if order is not None and (not actor.is_partner or partner_can_read_order(actor.user, order)) else None


def _not_found() -> Answer:
    return refused("주문을 찾을 수 없습니다.", 404)


def show_answer(order_id: int, actor: Actor) -> Answer:
    """보류 창에 보일 값."""
    db = get_db()
    order = _find(db, order_id, actor)
    return done(show_dialog(db, order, actor)) if order else _not_found()


def _changed(db: Any, order_id: int, actor: Actor) -> Answer:
    """그사이 주문이 바뀌었다는 답. 창을 다시 그릴 최신 값을 함께 준다."""
    order = _find(db, order_id, actor)
    if order is None:
        return _not_found()
    return jsonify({"success": False, "code": "HOLD_CHANGED", "error": _CHANGED, "data": show_dialog(db, order, actor)}), 409


def run(order_id: int, actor: Actor, command: Command) -> Answer:
    """보류를 바꾸고 저장한 뒤 최신 값을 돌려준다."""
    db = get_db()
    if _find(db, order_id, actor) is None:
        return _not_found()
    body = request.get_json(silent=True)
    try:
        written = command(db, order_id, actor, body if isinstance(body, dict) else {})
        db.commit()
    except (HoldInputError, ScheduleInputError) as why:
        db.rollback()
        return refused(str(why), 400)
    except HoldRefused as why:
        db.rollback()
        return refused(str(why), 403 if actor.is_partner else 409)
    except (HoldChanged, RevisionError, TransitionError):
        db.rollback()
        return _changed(db, order_id, actor)
    except Exception:
        db.rollback()
        raise
    for schedule in written or []:
        finalize_schedule_notifications(db, schedule)
    return show_answer(order_id, actor)


def hold_command(db: Any, order_id: int, actor: Actor, body: dict[str, Any]) -> list[ScheduleWrite]:
    """보류하기."""
    return put_on_hold(db, order_id, actor, read_hold_ask(body, actor.is_partner))


def change_command(db: Any, order_id: int, actor: Actor, body: dict[str, Any]) -> None:
    """더 기다리기."""
    keep_waiting(db, order_id, actor, read_wait_ask(body))


def release_command(db: Any, order_id: int, actor: Actor, body: dict[str, Any]) -> list[ScheduleWrite]:
    """보류 풀기."""
    return release(db, order_id, actor, read_release_ask(body, actor.is_partner))
