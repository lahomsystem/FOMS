"""생산 불량 한 건을 남긴다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service import defect_write, floor_alarm
from foms.areas.production_base.service.defect_board import request_key
from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
)
from foms.areas.production_base.service.part_mark_gates import GateRefusal
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.schemas.orders import (
    _POLICY_PRODUCTION_DEFECT,
    _PRODUCTION_DEFECTS_CAP,
)
from foms.core.order_doc import editing, execute_order_mutation
from models import Order, OrderEvent

_REPORTED = "PRODUCTION_DEFECT_REPORTED"


def report_defect(db: Any, order: Order, user: Any, user_id: Any, payload: dict[str, Any],
                  extra: defect_write.Extra, idempotency_key: str | None) -> dict[str, Any] | None:
    """불량을 남기고 답에 실을 값을 준다. 같은 키로 다시 온 요청이면 남기지 않고 None 을 준다.

    Raises:
        GateRefusal: 붙일 수 없는 사진이다.
        RevisionError: 같은 키로 다른 내용을 보냈거나 저장이 막혔다.
    """
    reason, order_id = payload["reason"], order.id
    key = request_key(user_id, idempotency_key)
    saved: dict[str, Any] = {}

    def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        saved.update(_write_defect(sess, orders[0], user, user_id, reason, extra, key))
        return {order_id: []}

    result = execute_order_mutation(
        db, actor_user_id=user_id, policy_id=_POLICY_PRODUCTION_DEFECT, order_ids=[order_id],
        scope_hash=_scope_hash("PRODUCTION_DEFECT", order_id), request_hash=_request_hash(payload),
        mutation=_mutate, idempotency_key=idempotency_key)
    if result.replayed:
        return None
    _audit_production(order, _REPORTED, user_id, note=reason, extra={"reason": reason, **extra.flags()})
    return saved


def _write_defect(sess: Any, order: Order, user: Any, user_id: Any, reason: str,
                  extra: defect_write.Extra, key: str | None) -> dict[str, Any]:
    """잠근 주문의 불량 표 · 주문 문서 · 이벤트에 한 건을 적는다. 사진이 막히면 아무것도 적지 않는다."""
    with editing(order) as sd:
        gate = defect_write.photo_gate(sess, order.id, extra.attachment_id, user_id)
        if gate is not None:
            raise GateRefusal(gate)
        now = datetime.datetime.now(datetime.timezone.utc)
        row = defect_write.record(sess, order, user, reason, key, now.replace(tzinfo=None), extra)
        entry = {"reason": reason, "at": now.isoformat(), "by_name": user.name if user else None, "defect_id": row.id}
        defects = _append_defect(sd, entry)
    event = OrderEvent(
        order_id=order.id, event_type=_REPORTED, created_by_user_id=user_id,
        payload={"reason": reason, "domain": "PRODUCTION_DOMAIN", "action": _REPORTED, "defect_id": row.id,
                 **extra.flags()})  # 메모 글은 싣지 않고 메모와 사진이 있는지만 적는다
    sess.add(event)
    defect_write.link_event(sess, row, event)
    floor_alarm.note(sess, "defect", order.id, user, label=reason)
    return {"defects": defects, "latest": entry, "total": len(defects), "defect_id": row.id}


def _append_defect(sd: dict[str, Any], entry: dict[str, Any]) -> list[Any]:
    """주문 문서의 불량 목록 끝에 더하고, 한도를 넘으면 오래된 것부터 뺀 목록을 준다."""
    production = sd.get("production")
    if not isinstance(production, dict):
        production = sd["production"] = {}
    before = production.get("defects")
    defects = [*(before if isinstance(before, list) else []), entry][-_PRODUCTION_DEFECTS_CAP:]
    production["defects"] = defects
    return defects
