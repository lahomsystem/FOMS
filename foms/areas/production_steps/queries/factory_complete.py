"""공장 완료와 완료 취소를 주문에 저장한다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.complete_order import (
    FACTORY_COMPLETED_EVENT,
    FACTORY_UNCOMPLETED_EVENT,
    POLICY_FACTORY_DONE,
    AuditFn,
    apply_complete_side_effects,
    transition_complete,
    write_factory_done,
)
from foms.areas.production_base.service.factory_constants import factory_label
from foms.areas.production_base.service.factory_marks import clear_factory_marks
from foms.areas.production_base.service.order_write_helpers import (
    hold_active,
    is_rework_completion,
    replay_from,
    request_hash,
    scope_hash,
    stage_quest_block,
    steps_incomplete_block,
    transition_error_response,
)
from foms.core.order_doc import editing, execute_order_mutation
from foms.core.order_doc import read_doc
from foms.services.order_hold.gate import pass_hold
from foms.services.orders.drawing_factory import factory_done_entry, present_factories
from foms.services.orders.order_transition_service import TransitionError
from foms.core.order_doc import RevisionError
from foms.services.orders.state_axes import read_main_stage
from models import Order, OrderEvent


def factory_done_payload(sd: Any) -> dict[str, Any]:
    """도면이 있는 공장마다 완료 표시를 담는다. 완료하지 않은 공장은 None."""
    return {str(f): factory_done_entry(sd, f) for f in present_factories(sd)}


def write_mark(db: Any, order: Order, user: Any, factory: int, done: bool, body: dict[str, Any],
                idem_key: Optional[str], audit: AuditFn) -> Any:
    """공장 완료 표시만 쓰거나 지운다. 주문 단계는 그대로다. 같은 키로 다시 온 요청이면 아무것도 쓰지 않는다."""
    order_id = int(order.id)
    user_id = getattr(user, "id", None)
    label = factory_label(factory)

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        if done and hold_active(read_doc(locked[0].structured_data))[0]:
            pass_hold(sess, locked[0], "PRODUCTION", user_id)
        with editing(locked[0]) as sd:
            entry = write_factory_done(sd, factory, user) if done else None
            if not done:
                clear_factory_marks(sd, (factory,))
        payload = {"factory": factory, "domain": "PRODUCTION_DOMAIN", "by_name": getattr(user, "name", None),
                   "action": FACTORY_COMPLETED_EVENT if done else FACTORY_UNCOMPLETED_EVENT}
        if entry is not None:
            payload["keys"] = entry["keys"]
        sess.add(OrderEvent(order_id=order_id, event_type=payload["action"], payload=payload, created_by_user_id=user_id))
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    try:
        result = execute_order_mutation(db, actor_user_id=user_id, policy_id=POLICY_FACTORY_DONE, order_ids=[order_id],
                                        scope_hash=scope_hash(f"PRODUCTION_FACTORY_DONE:{factory}", order_id),
                                        request_hash=request_hash(body), idempotency_key=idem_key, mutation=_mutate)
    except RevisionError as exc:
        db.rollback()
        return transition_error_response(exc)
    if not result.replayed:
        audit(order, FACTORY_COMPLETED_EVENT if done else FACTORY_UNCOMPLETED_EVENT, user_id,
              note=f"{label} 제작 완료" if done else f"{label} 완료 취소", extra={"factory": factory})
    db.commit()
    sd = read_doc(order.structured_data)
    return {"success": True, "data": {"factory_done": factory_done_payload(sd), "stage": "PRODUCTION", "final": False,
                                              "changed": not result.replayed}, "error": None}


def final_complete(db: Any, order: Order, user: Any, sd: dict[str, Any], marks: list[Any], body: dict[str, Any],
                    idem_key: Optional[str], audit: AuditFn, *, again: bool = False) -> Any:
    """마지막 공장이 끝나 주문 전체를 제작 완료하고 시공 대기로 넘긴다. 승인이나 남은 공정이 막으면 그 답을 돌려준다.

    ``again`` 은 저장은 됐는데 답만 끊겨 같은 키로 다시 온 요청이다. 조건을 다시 보지 않고 첫 저장을 확인해 답한다.
    """
    for blocked in () if again else (stage_quest_block(sd, "PRODUCTION", "생산"), steps_incomplete_block(sd, marks)):
        if blocked is not None:
            return blocked
    user_id = getattr(user, "id", None)
    try:
        result = transition_complete(db, int(order.id), user_id, replay_from("PRODUCTION_COMPLETE", read_main_stage(order), again), body,
                                     idem_key, None)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error_response(exc)
    if not result.replayed:
        apply_complete_side_effects(db, order, user, user_id, False, hold_active(sd)[0], is_rework_completion(sd), result.event_id,
                                     audit=audit)
    db.commit()
    floor_alarm.flush(db)
    sd = read_doc(order.structured_data)
    return {"success": True, "data": {"factory_done": factory_done_payload(sd), "stage": "CONSTRUCTION", "final": True,
                                              "changed": not result.replayed}, "error": None}
