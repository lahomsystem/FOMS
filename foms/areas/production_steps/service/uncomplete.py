"""제작 완료를 취소해 제작 중으로 되돌린다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from foms.areas.production_base.service.order_write_helpers import _replay_from
from foms.areas.production_base.service.rework_sheets import ReworkPick, ReworkRefusal
from foms.areas.production_base.service.uncomplete_pick import (
    read_uncomplete_pick,
    wants_pick,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_UNCOMPLETE
from foms.areas.production_steps.service.order_changes import (
    _apply_uncomplete_side_effects,
)
from foms.areas.production_steps.service.order_request import (
    OrderRequest,
    Refused,
    wrong_stage,
)
from foms.services.orders.gate_helpers import idempotency_receipt_exists


def cancel_completion(req: OrderRequest, *, idempotency_key: str | None) -> ReworkPick | None:
    """완료를 취소하고 고른 도면을 준다. 도면을 고르지 않은 요청이면 모두 되돌리고 None 을 준다.

    보류 중이어도 되돌릴 수 있고, 보류는 그대로 남는다.

    Raises:
        Refused: 제작 완료 단계가 아니거나 고른 것이 맞지 않다.
    """
    pick = _read_pick(req)
    replay = idempotency_receipt_exists(req.db, req.user_id, _POLICY_PRODUCTION_UNCOMPLETE, idempotency_key)
    if not replay and req.order.erp_stage_code not in ("시공", "CONSTRUCTION"):
        req.check(wrong_stage("제작 완료일 때만 완료 취소할 수 있어요."), "INVALID_STAGE")
    expected_from = _replay_from("PRODUCTION_UNCOMPLETE", req.from_stage, replay)
    result = req.move_to_production("PRODUCTION_UNCOMPLETE", expected_from, idempotency_key)
    if not result.replayed:
        _apply_uncomplete_side_effects(req.db, req.order, req.user, req.user_id, result.event_id,
                                       req.body.get("factories"), pick)
    req.record_override(req.from_stage, "PRODUCTION")
    return pick


def _read_pick(req: OrderRequest) -> ReworkPick | None:
    """요청이 고른 도면. 고르는 칸이 없는 요청이면 None. 잘못 고른 것은 관리자도 건너뛰지 못한다."""
    if not wants_pick(req.body):
        return None
    try:
        return read_uncomplete_pick(req.user, req.order.structured_data, req.body)
    except ReworkRefusal as refusal:
        raise Refused(refusal.body(), refusal.status) from refusal
