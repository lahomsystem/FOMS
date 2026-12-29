"""보류한 주문을 다음 단계로 넘기기 전에 한 번 묻는다. 막지는 않는다. 옛 코드와 새 코드가 함께 부른다.

전이 엔진이 이 파일을 부르므로, 여기서는 엔진을 부르는 코드를 가져다 쓰지 않는다. 물음에 실을 내용은 ``ask.py`` 가 만든다.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, NoReturn, Optional

from flask import g, has_request_context, request

from foms.core.clock import now_utc_naive
from foms.core.order_doc import RevisionError, read_doc
from foms.services.order_hold.access import can_release, enabled
from foms.services.order_hold.items import held_lines, names_of
from foms.services.order_hold.reasons import AS_STAGE, STAGE_NAMES, stage_of
from foms.services.order_hold.schemas import KEPT_EVENT, RELEASED_EVENT
from foms.services.order_hold.scope import NONE, ON_HOLD, SOME, hold_scope, read_hold_doc
from foms.services.order_hold.settle import Actor, add_history, end_hold, take, write_down
from foms.services.orders.remake_state import remake_open
from foms.services.orders.state_axes import AXIS_MAIN, read_main_stage
from models import Order, OrderEvent, User

HOLD_CONFIRM, HOLD_REASON_NEEDED = "HOLD_CONFIRM", "HOLD_REASON_NEEDED"
KEEP, RELEASE = "keep", "release"
#: 잘못 누른 것을 되돌리는 명령. 다음 단계로 넘기는 것이 아니므로 묻지 않는다.
UNDO_COMMANDS = frozenset({"PRODUCTION_UNCOMPLETE", "CONSTRUCTION_UNDO"})


class HoldStop(RevisionError):
    """보류 때문에 아직 넘기지 않았다. 단계를 옮기는 주소들이 이미 받고 있는 오류라서 되돌리기까지 그대로 된다."""

    asks_user = True  # 되묻는 답이라 오류 기록에 남기지 않는다(``error_logging.py``)

    def __init__(self, message: str, code: str, status: int, order_id: int, next_stage: str) -> None:
        super().__init__(message)
        self.error_code, self.status_code = code, status
        self.order_id, self.next_stage = order_id, next_stage


def is_held(order: Any) -> bool:
    """보류 중인지. 공장 화면의 보류만 켜져 있는 옛 주문도 보류로 본다."""
    sd = read_doc(order.structured_data)
    return hold_scope(sd, order.status) != NONE or bool(factory_badge(sd))


def factory_badge(sd: dict[str, Any]) -> dict[str, Any]:
    """공장 화면에 켜져 있는 보류(``production.hold``). 꺼져 있으면 빈 dict 다."""
    production = sd.get("production")
    badge = production.get("hold") if isinstance(production, dict) else None
    return badge if isinstance(badge, dict) and badge.get("active") else {}


def _stop(message: str, code: str, status: int, order_id: int, next_stage: str) -> NoReturn:
    stop = HoldStop(message, code, status, order_id, next_stage)
    if has_request_context():
        g.order_hold_stop = stop
    raise stop


def read_choice(order_id: int = 0, next_stage: str = "") -> Optional[str]:
    """직원이 고른 답. ``keep`` 은 보류한 채, ``release`` 는 풀고 넘긴다. 아직 고르지 않았으면 None 이다.

    공장의 옛 화면이 보내는 ``release_hold`` 도 풀고 넘기는 것으로 읽는다.

    Raises:
        HoldStop: 모르는 값을 보냈다(400).
    """
    if not has_request_context():
        return None
    if getattr(g, "order_hold_keeps", False):
        return KEEP
    sent = request.get_json(silent=True)
    body = sent if isinstance(sent, dict) else request.form
    choice = body.get("hold_choice")
    if choice is None:
        return RELEASE if body.get("release_hold") is True else None
    if choice not in (KEEP, RELEASE):
        _stop("보류를 어떻게 할지 다시 골라 주세요.", "HOLD_CHOICE_INVALID", 400, order_id, next_stage)
    return choice


@contextmanager
def keeping_hold() -> Iterator[None]:
    """주문서를 저장할 때 단계가 저절로 바뀌는 길. 저장은 이미 끝나 물어볼 수 없으므로 보류한 채 넘긴다."""
    g.order_hold_keeps = True
    try:
        yield
    finally:
        g.pop("order_hold_keeps", None)


def must_ask(order: Any, target: Any) -> bool:
    """``target`` 으로 바꾸기 전에 이 주문은 빼고 물어야 하는지. 여러 주문을 한꺼번에 바꿀 때 본다."""
    return enabled() and moves_on(order, target) and is_held(order) and read_choice(order.id) is None


def moves_on(order: Any, target: Any) -> bool:
    """상태를 ``target`` 으로 바꾸면 단계가 넘어가는지.

    출고 상태 · AS 접수 · 휴지통은 아니다. AS 완료는 그것으로 주문이 끝날 때만 그렇다.
    """
    if target == "AS_COMPLETED":
        return ends_with_as(order)
    is_stage = target == "COMPLETED" or target in STAGE_NAMES and target != AS_STAGE
    return is_stage and (target != read_main_stage(order) or order.status == ON_HOLD)


def ends_with_as(order: Any) -> bool:
    """AS 를 끝내면 주문이 끝나는지. 앞 단계나 재시공이 남아 있으면 AS 가 끝나도 주문은 그 단계에 있다."""
    stage = read_main_stage(order)
    return stage == "COMPLETED" or stage == "CS" and not remake_open(order)


def needs_reason(status: Any) -> bool:
    """상태에서 '보류'를 골랐는지. 까닭 없는 보류를 만들지 않고 보류 창을 띄우게 한다."""
    return enabled() and status == ON_HOLD


def pass_hold(db: Any, order: Order, next_stage: str, user_id: Any) -> bool:
    """보류한 주문을 ``next_stage`` 로 넘겨도 되는지 보고, 고른 대로 보류를 남기거나 끝낸다.

    부르는 쪽의 저장에 함께 실린다. 넘기기가 실패해 되돌리면 보류와 이력도 되돌아간다. 완료로 넘기면 무엇을 골랐든 보류가 끝난다.
    주문 문서를 고치므로, 부르는 쪽은 이 함수를 부른 뒤에 문서 사본을 떠야 한다.

    Returns:
        보류한 채 넘기면 True.

    Raises:
        HoldStop: 아직 고르지 않았거나(409), 모르는 값이거나(400), 보류를 풀 수 없는 사람이다(403).
    """
    if not enabled() or not is_held(order):
        return False
    choice = read_choice(order.id, next_stage)
    if choice is None:
        _stop("보류 중인 주문입니다. 보류한 채 넘길지, 풀고 넘길지 골라 주세요.", HOLD_CONFIRM, 409, order.id, next_stage)
    user = db.get(User, user_id)
    if choice == RELEASE and not can_release(user, order):
        _stop("이 보류는 풀 수 없습니다. 보류한 채 넘겨 주세요.", "HOLD_RELEASE_DENIED", 403, order.id, next_stage)
    take(db, order)
    sd, is_kept = read_doc(order.structured_data), choice == KEEP and next_stage != "COMPLETED"
    reason = read_hold_doc(sd).get("reason") or factory_badge(sd).get("reason") or ""
    facts = {"reason": reason, "stage": stage_of(order), "next_stage": next_stage,
             "items": names_of(held_lines(sd, order.status)) if hold_scope(sd) == SOME else []}
    if is_kept:
        write_down(order, stage_of(order))
    else:
        end_hold(order, user.name)
    event = OrderEvent(order_id=order.id, event_type=KEPT_EVENT if is_kept else RELEASED_EVENT, payload={},
                       created_by_user_id=user.id, created_at=now_utc_naive())
    db.add(event)
    add_history(order, Actor(user, user.role == "PARTNER"), event, reason, **facts)
    return is_kept


def pass_hold_on_write(db: Any, order: Order, target: Any, user_id: Any) -> None:
    """전이 엔진을 거치지 않고 상태를 바로 쓰기 앞에서 부른다. 단계가 넘어가지 않는 상태면 묻지 않는다.

    Raises:
        HoldStop: 먼저 물어야 하거나 고른 대로 할 수 없다.
    """
    if enabled() and moves_on(order, target):
        pass_hold(db, order, "COMPLETED" if target == "AS_COMPLETED" else target, user_id)


def pass_hold_on_as_end(db: Any, order: Order, user_id: Any) -> None:
    """AS 를 끝내기 바로 앞에서 부른다. 그것으로 주문이 끝날 때만 묻는다.

    Raises:
        HoldStop: 먼저 물어야 하거나 고른 대로 할 수 없다.
    """
    if ends_with_as(order):
        pass_hold(db, order, "COMPLETED", user_id)


def pass_hold_on_move(db: Any, order: Order, axis: str, command_id: str, stages: tuple[Any, str], user_id: Any) -> None:
    """전이 엔진이 단계를 옮기기 바로 앞에서 부른다. ``stages`` 는 지금 단계와 옮길 단계다.

    Raises:
        HoldStop: 먼저 물어야 하거나 고른 대로 할 수 없다.
    """
    is_moving = stages[0] != stages[1] or order.status == ON_HOLD  # 상태 글이 보류면 같은 단계를 골라도 글이 바뀐다
    if axis == AXIS_MAIN and command_id not in UNDO_COMMANDS and is_moving:
        pass_hold(db, order, stages[1], user_id)
