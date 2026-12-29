"""보류한 주문을 넘기려 할 때 화면에 보낼 물음을 만든다."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from foms.core.order_doc import read_doc
from foms.services.order_hold.access import can_release
from foms.services.order_hold.gate import HOLD_CONFIRM, HOLD_REASON_NEEDED, HoldStop, factory_badge, must_ask, needs_reason
from foms.services.order_hold.reasons import STAGE_NAMES, stage_of
from foms.services.order_hold.scope import NONE, hold_scope
from foms.services.order_hold.view import show_hold, show_order
from foms.services.partners.orders import partner_stage_label
from models import Order, User

#: 목록에서 여러 주문을 한꺼번에 '보류'로 바꾸려 할 때의 글.
HOLD_ONE_BY_ONE = "보류는 까닭을 적어야 합니다. 주문을 열어 [보류] 단추로 하나씩 해 주세요."


def held_note(order_ids: Sequence[int]) -> str:
    """목록에서 보류한 주문을 빼고 바꾼 뒤 보일 글."""
    numbers = ", ".join(f"#{order_id}" for order_id in order_ids)
    return f"보류 중인 주문 {len(order_ids)}건은 상태를 바꾸지 않았습니다({numbers}). 주문을 열어 보류를 먼저 확인해 주세요."


def held_order(order: Order, user: User) -> dict[str, Any]:
    """보류한 주문 하나. 보류 내용과, 이 사람이 풀 수 있는지."""
    sd = read_doc(order.structured_data)
    if hold_scope(sd, order.status) == NONE:  # 공장 화면의 보류만 켜져 있는 옛 주문
        badge = factory_badge(sd)
        workflow = {**read_doc(sd.get("workflow")), "hold": {**badge, "held_at": badge.get("at")}}
        sd = {**sd, "workflow": workflow}
    partner_org_id = order.partner_org_id if user.role == "PARTNER" else None
    return {**show_order(order), "stage": stage_of(order) or "", "hold": show_hold(sd, order.status, partner_org_id),
            "can_release": can_release(user, order)}


def answer_body(db: Any, stop: HoldStop, user: User) -> dict[str, Any]:
    """``stop`` 을 화면이 읽을 답으로 바꾼다. 물음이면 보류 창에 보일 값을 싣는다."""
    body = {"success": False, "code": stop.error_code, "error": str(stop), "message": str(stop), "data": None}
    order = db.get(Order, stop.order_id) if stop.error_code == HOLD_CONFIRM else None
    if order is None:
        return body
    is_partner, stage = user.role == "PARTNER", stop.next_stage
    name = partner_stage_label(stage) if is_partner else STAGE_NAMES.get(stage, "완료")
    return {**body, "data": {**held_order(order, user), "next_stage": stage, "next_stage_name": name,
                             "completes": stage == "COMPLETED"}}


def set_aside(orders: Sequence[Order], target: Any, user: User) -> tuple[list[Order], list[dict[str, Any]]]:
    """한꺼번에 ``target`` 으로 바꿀 주문에서 보류한 주문을 뺀다. (바꿀 주문, 답의 ``blocked_hold`` 에 실을 목록)"""
    held = {order.id for order in orders if must_ask(order, target)}
    return [order for order in orders if order.id not in held], [held_order(order, user) for order in orders if order.id in held]


def all_held_body(blocked: list[dict[str, Any]]) -> dict[str, Any]:
    """고른 주문이 모두 보류 중이라 하나도 바꾸지 않았을 때의 답."""
    message = "고른 주문이 모두 보류 중입니다. 보류한 채 넘길지, 풀고 넘길지 골라 주세요."
    return {"success": False, "code": HOLD_CONFIRM, "error": message, "message": message, "data": {"blocked_hold": blocked}}


def left_as_is_note(order: Order, target: Any) -> str:
    """물음 창을 띄울 수 없는 화면에서, 상태를 바꾸지 않은 까닭. 그대로 바꿔도 되면 빈 글이다."""
    if needs_reason(target):
        return "주문 상태는 그대로 두고 나머지만 저장했습니다. 보류는 주문의 [보류] 단추로 해 주세요."
    if must_ask(order, target):
        return "보류 중인 주문이라 주문 상태는 그대로 두고 나머지만 저장했습니다. 보류를 먼저 풀어 주세요."
    return ""


def reason_needed_body() -> dict[str, Any]:
    """상태에서 '보류'를 골랐을 때의 답. 화면은 보류 창을 띄운다."""
    message = "보류하는 까닭을 먼저 골라 주세요."
    return {"success": False, "code": HOLD_REASON_NEEDED, "error": message, "message": message, "data": None}
