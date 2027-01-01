"""공장 하나의 제작 완료와 완료 취소. 할 수 있는지 판정하고, 마지막 공장이면 주문까지 완료한다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.production_base.service.complete_order import POLICY_PRODUCTION_COMPLETE, AuditFn
from foms.areas.production_base.service.factory_marks import done_table
from foms.areas.production_base.service.factory_constants import factory_label
from foms.areas.production_base.service.factory_home import factory_left_message
from foms.areas.production_base.service.order_write_helpers import hold_active
from foms.areas.production_base.service.part_access import (
    LEAD_ONLY_STEPS_CODE,
    can_complete_order,
    can_finish_factory,
    can_revert_completed,
    factory_complete_lead_only_message,
    factory_uncomplete_lead_only_message,
)
from foms.areas.production_base.service.part_mark_gates import (
    DRAWING_REVISING,
    REVISING_MESSAGE,
    hold_message,
)
from foms.areas.production_base.service.part_mark_rules import subject_particle
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import complete_state
from foms.areas.production_steps.queries.factory_complete import (
    final_complete,
    write_mark,
    factory_done_payload,
)
from foms.core.order_doc import read_doc
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.orders.drawing_factory import factory_done_entry, present_factories
from foms.services.orders.drawing_fix import (
    blocked,
    factory_complete_blocked,
    per_drawing_numbers,
)
from foms.core.order_doc import lock_order_row
from foms.services.orders.gate_helpers import idempotency_receipt_exists
from foms.services.orders.state_axes import read_main_stage
from models import Order

logger = logging.getLogger(__name__)


def _fail(status: int, code: str, message: str, **extra: Any) -> Any:
    return {"success": False, "data": {"code": code, **extra}, "error": message}, status


def _done_by_other_message(sd: dict[str, Any], factory: Optional[int] = None) -> str:
    """그사이 다른 사람이 완료했다는 글. ``factory`` 를 주면 그 공장을, 안 주면 주문 전체를 완료한 사람을 적는다."""
    if factory is not None:
        name = str((factory_done_entry(sd, factory) or {}).get("by_name") or "").strip()
        what = f"{factory_label(factory)} 제작 완료"
    else:
        history = ((sd.get("workflow") or {}).get("history") or []) if isinstance(sd.get("workflow"), dict) else []
        last = next((h for h in reversed(history) if isinstance(h, dict) and h.get("stage") == "CONSTRUCTION"), {})
        name, what = str(last.get("updated_by") or "").strip(), "제작 완료"
    who = f"{subject_particle(name)} " if name else ""
    return f"그사이 {who}{what}했어요. 더 할 일은 없어요."


def _revising_fail(sd: dict[str, Any], factory: int, final: bool) -> Optional[Any]:
    """도면을 고치는 중이면 거절하는 답, 아니면 None.

    그 공장 도면이 막혔는지 본다. 마지막 공장이면 주문이 함께 완료되므로 다른 공장 도면이 막혀도 거절한다.
    """
    block = blocked(sd)
    if block.whole:
        return _fail(409, DRAWING_REVISING, REVISING_MESSAGE)
    if not factory_complete_blocked(sd, factory, final=final, block=block):
        return None
    numbers = per_drawing_numbers(sd, block=block, factory=None if final else factory)
    return _fail(409, DRAWING_REVISING, REVISING_MESSAGE, factory=factory, numbers=numbers)


def _factory_gate(db: Any, order: Optional[Order], user: Any, factory: int, done: bool) -> Optional[Any]:
    """권한 · 공장 · 단계를 보고 거절하는 답, 괜찮으면 None. 주문을 잠근 뒤에 부른다."""
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
    if not can_finish_factory(user, factory):
        return _fail(403, "FACTORY_FORBIDDEN", f"{factory_label(factory)} 제작 완료는 {factory_label(factory)} 계정이나 관리자만 할 수 있어요.",
                     factory=factory)
    if not done and not can_revert_completed(user):
        return _fail(403, LEAD_ONLY_STEPS_CODE, factory_uncomplete_lead_only_message(factory), factory=factory)
    if done and not can_complete_order(user):
        return _fail(403, LEAD_ONLY_STEPS_CODE, factory_complete_lead_only_message(factory), factory=factory)
    sd = read_doc(order.structured_data)
    if factory not in present_factories(sd):
        return _fail(409, "NO_FACTORY_SHEETS", f"이 주문에는 {factory_label(factory)} 도면이 없어요.", factory=factory)
    stage = read_main_stage(order)
    if stage != "PRODUCTION":
        later = order.erp_stage_code in ("시공", "CONSTRUCTION") or stage in ("CONSTRUCTION", "CS", "COMPLETED")
        message = _done_by_other_message(sd) if later and done else "생산 단계 주문이 아니에요. 다시 받아 주세요."
        return _fail(409, "INVALID_STAGE", message, stage=stage)
    return None


def _unchanged(sd: dict[str, Any]) -> Any:
    """이미 그렇게 되어 있어 아무것도 쓰지 않았다는 답."""
    return {"success": True, "data": {"factory_done": factory_done_payload(sd), "stage": "PRODUCTION",
                                      "final": False, "changed": False}, "error": None}


def _already_so(sd: dict[str, Any], user: Any, factory: int, done: bool) -> Optional[Any]:
    """완료할 것을 이미 완료했거나 취소할 완료가 없으면 그 답, 할 일이 있으면 None."""
    if not done:
        return None if str(factory) in done_table(sd) else _unchanged(sd)
    alive = factory_done_entry(sd, factory)
    if alive is None:
        return None
    if alive.get("by_user_id") not in (None, getattr(user, "id", None)):
        return _fail(409, "FACTORY_DONE_ALREADY", _done_by_other_message(sd, factory), factory=factory)
    return _unchanged(sd)


def _is_last_factory(sd: dict[str, Any], factory: int) -> bool:
    """도면이 있는 다른 공장이 모두 완료했는지."""
    return all(factory_done_entry(sd, other) is not None for other in present_factories(sd) if other != factory)


def _complete_factory(db: Any, order: Order, user: Any, sd: dict[str, Any], body: dict[str, Any],
                      idem_key: Optional[str], *, factory: int, audit: AuditFn) -> Any:
    """보류 · 도면 수정 · 덜 끝난 파트가 없으면 공장을 완료한다. 마지막 공장이면 주문을 시공 대기로 넘긴다."""
    if hold_active(sd)[0] and not asks_before_moving():
        return _fail(409, "HOLD_ACTIVE", hold_message(can_revert_completed(user)))
    final = _is_last_factory(sd, factory)
    revising = _revising_fail(sd, factory, final)
    if revising is not None:
        return revising
    marks = order_marks(db, order.id)
    state = complete_state(sd, marks, factory=factory)
    if not state["ready"]:
        return _fail(409, "FACTORY_NOT_READY", factory_left_message(factory, state), factory=factory, left=state["left"])
    if final:
        return final_complete(db, order, user, sd, marks, body, idem_key, audit)
    return write_mark(db, order, user, factory, True, body, idem_key, audit)


def finish_factory(db: Any, order_id: int, user: Any, body: dict[str, Any], idem_key: Optional[str], *, factory: int,
                   done: bool, audit: AuditFn) -> Any:
    """공장 하나를 제작 완료하거나(``done=True``) 완료 취소하고 답을 돌려준다. 저장까지 여기서 한다.

    주문을 먼저 잠그고 판정한다. 안 그러면 두 공장이 동시에 완료할 때 둘 다 마지막이 아니라고 보아 주문이 생산에 남는다.

    Args:
        body: 요청 내용. 같은 ``idem_key`` 로 다른 내용을 보낸 것을 알아채는 데 쓴다.
        audit: 감사 기록 한 줄을 남기는 함수.
    """
    try:
        order = lock_order_row(db, order_id)
        if done and order is not None and idempotency_receipt_exists(db, getattr(user, "id", None), POLICY_PRODUCTION_COMPLETE, idem_key):
            return final_complete(db, order, user, read_doc(order.structured_data), [], body, idem_key, audit, again=True)
        refused = _factory_gate(db, order, user, factory, done)
        if refused is not None:
            return refused
        sd = read_doc(order.structured_data)
        settled = _already_so(sd, user, factory, done)
        if settled is not None:
            return settled
        if not done:
            return write_mark(db, order, user, factory, False, body, idem_key, audit)
        return _complete_factory(db, order, user, sd, body, idem_key, factory=factory, audit=audit)
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고, 화면이 읽을 수 있는 답으로 바꾼다.
        db.rollback()
        logger.exception("[PRODUCTION] factory-done failed order=%s factory=%s", order_id, factory)
        return _fail(500, "SAVE_FAILED", "저장하지 못했어요. 잠시 뒤 다시 해 주세요.")
