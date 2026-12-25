"""factory_complete.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import copy
from typing import Any, Optional

from flask import jsonify
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service.complete_order import (
    AuditFn,
    FACTORY_COMPLETED_EVENT,
    FACTORY_UNCOMPLETED_EVENT,
    POLICY_FACTORY_DONE,
    _apply_complete_side_effects,
    _transition_complete,
    write_factory_done,
)
from foms.areas.production_base.service.factory_constants import factory_label
from foms.areas.production_base.service.order_write_helpers import (
    _is_rework_completion,
    _request_hash,
    _scope_hash,
    _stage_quest_block,
    _steps_incomplete_block,
    _transition_error_response,
)
from foms.services.erp_display import _ensure_dict
from foms.services.orders.drawing_factory import factory_done_entry, present_factories
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import RevisionError, execute_order_mutation
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.complete_order import clear_factory_marks
from models import Order, OrderEvent


def factory_done_payload(sd: Any) -> dict[str, Any]:
    """응답 ``factory_done`` — 있는 공장마다 살아 있는 표지(없으면 None)."""
    return {str(f): factory_done_entry(sd, f) for f in present_factories(sd)}


def _write_mark(db: Any, order: Order, user: Any, factory: int, done: bool, body: dict[str, Any],
                idem_key: Optional[str], audit: AuditFn) -> Any:
    """마지막이 아닌 공장 완료 · 공장 완료 취소 — 표지만(단계 그대로, 버전 +1, 이벤트 · 감사). 다시 보냄(replay)은 바뀜 없음 · 감사 0."""
    order_id = int(order.id)
    user_id = getattr(user, "id", None)
    label = factory_label(factory)

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        target = locked[0]
        sd = copy.deepcopy(_ensure_dict(target.structured_data))
        entry = write_factory_done(sd, factory, user) if done else None
        if not done:
            clear_factory_marks(sd, (factory,))
        target.structured_data = sd
        flag_modified(target, "structured_data")
        payload = {"factory": factory, "domain": "PRODUCTION_DOMAIN", "by_name": getattr(user, "name", None),
                   "action": FACTORY_COMPLETED_EVENT if done else FACTORY_UNCOMPLETED_EVENT}
        if entry is not None:
            payload["keys"] = entry["keys"]
        sess.add(OrderEvent(order_id=order_id, event_type=payload["action"], payload=payload, created_by_user_id=user_id))
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    try:
        result = execute_order_mutation(db, actor_user_id=user_id, policy_id=POLICY_FACTORY_DONE, order_ids=[order_id],
                                        scope_hash=_scope_hash(f"PRODUCTION_FACTORY_DONE:{factory}", order_id),
                                        request_hash=_request_hash(body), idempotency_key=idem_key, mutation=_mutate)
    except RevisionError as exc:
        db.rollback()
        return _transition_error_response(exc)
    if not result.replayed:  # 같은 멱등 열쇠로 다시 온 요청(쓰기 0)은 감사 줄을 더 쓰지 않는다
        audit(order, FACTORY_COMPLETED_EVENT if done else FACTORY_UNCOMPLETED_EVENT, user_id,
              note=f"{label} 제작 완료" if done else f"{label} 완료 취소", extra={"factory": factory})
    db.commit()
    sd = _ensure_dict(order.structured_data)
    return jsonify({"success": True, "data": {"factory_done": factory_done_payload(sd), "stage": "PRODUCTION", "final": False,
                                              "changed": not result.replayed}, "error": None})


def _final_complete(db: Any, order: Order, user: Any, sd: dict[str, Any], marks: list[Any], body: dict[str, Any],
                    idem_key: Optional[str], audit: AuditFn) -> Any:
    """마지막 공장 완료 = 지금 제작 완료 길(승인 · 남은 단계 게이트 → 전이 → 곁일이 남은 표지를 같은 deepcopy 에 씀) → 시공 대기."""
    for blocked in (_stage_quest_block(sd, "PRODUCTION", "생산"), _steps_incomplete_block(sd, marks)):
        if blocked is not None:
            return blocked
    user_id = getattr(user, "id", None)
    try:
        result = _transition_complete(db, int(order.id), user_id, read_main_stage(order), body, idem_key, None)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return _transition_error_response(exc)
    if not result.replayed:
        _apply_complete_side_effects(db, order, user, user_id, False, False, _is_rework_completion(sd), result.event_id,
                                     audit=audit)
    db.commit()
    sd = _ensure_dict(order.structured_data)
    return jsonify({"success": True, "data": {"factory_done": factory_done_payload(sd), "stage": "CONSTRUCTION", "final": True,
                                              "changed": True}, "error": None})
