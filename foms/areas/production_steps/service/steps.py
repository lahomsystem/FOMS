"""주문의 공정 칸 하나를 켜거나 끈다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.factory_home import factory_step_fields
from foms.areas.production_base.service.factory_scope import order_factory_gate
from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
)
from foms.areas.production_base.service.part_access import can_revert_completed
from foms.areas.production_base.service.part_mark_gates import (
    GateRefusal,
    step_cell_gate,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import (
    complete_ready,
    step_api_extras,
)
from foms.areas.production_base.service.steps import STEP_VIA_SHEET, set_production_step
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_STEP
from foms.core.order_doc import editing, execute_order_mutation
from foms.services.orders.drawing_fix import confirm_extras
from models import Order, OrderEvent

_CHECKED = "PRODUCTION_STEP_CHECKED"


def toggle_step(db: Any, order: Order, user: Any, user_id: Any, payload: dict[str, Any],
                idempotency_key: str | None) -> dict[str, Any]:
    """``payload`` 의 공정 칸 ``key`` 를 ``done`` 으로 바꾸고, 화면이 다시 그릴 값을 준다.

    Raises:
        GateRefusal: 남의 공장 주문이거나 도면 카드가 정하는 칸이다.
        RevisionError: 다른 사람이 먼저 바꿨거나 같은 키로 다른 내용을 보냈다.
    """
    key, done, order_id = payload["key"], payload["done"], order.id
    shown: dict[str, Any] = {}

    def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        shown.update(_write_step(sess, orders[0], user, user_id, key, done))
        return {order_id: []}

    execute_order_mutation(
        db, actor_user_id=user_id, policy_id=_POLICY_PRODUCTION_STEP, order_ids=[order_id],
        scope_hash=_scope_hash("PRODUCTION_STEP", order_id), request_hash=_request_hash(payload),
        mutation=_mutate, idempotency_key=idempotency_key)
    _audit_production(order, _CHECKED, user_id, note=f"{key}: {'완료' if done else '해제'}",
                      extra={"step": key, "done": done})
    return shown


def _write_step(sess: Any, order: Order, user: Any, user_id: Any, key: str, done: bool) -> dict[str, Any]:
    """잠근 주문의 공정 칸을 바꾸고 이벤트를 남긴다. 막히면 주문은 그대로다."""
    with editing(order) as sd:
        marks = order_marks(sess, order.id)
        gate = order_factory_gate(user, sd) or step_cell_gate(sd, marks, key, done, lead=can_revert_completed(user))
        if gate is not None:
            raise GateRefusal(gate)
        by_name = user.name if user else None
        steps = set_production_step(sd, key, done, by_name=by_name, via=STEP_VIA_SHEET,
                                    at_iso=datetime.datetime.now(datetime.timezone.utc).isoformat())
        sess.add(OrderEvent(
            order_id=order.id, event_type=_CHECKED, created_by_user_id=user_id,
            payload={"key": key, "done": done, "domain": "PRODUCTION_DOMAIN", "action": _CHECKED,
                     "via": STEP_VIA_SHEET, "by_name": by_name}))
    return {"steps": steps, "complete_ready": complete_ready(sd, marks),
            "extras": {**step_api_extras(sd, marks), **factory_step_fields(sd, marks), **confirm_extras(sd)}}
