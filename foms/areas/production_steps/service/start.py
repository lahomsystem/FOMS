"""제작 대기 주문의 제작을 시작한다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.order_write_helpers import (
    _current_production_run,
    _hold_active,
    _hold_block_response,
    _request_hash,
    _scope_hash,
    _stage_quest_block,
    _transition_error_response,
)
from foms.areas.production_base.service.start_run import started_event
from foms.areas.production_steps.queries.orders import _drawing_block_response
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_START
from foms.areas.production_steps.service.order_changes import _apply_start_side_effects
from foms.areas.production_steps.service.order_request import (
    OrderRequest,
    Refused,
    wrong_stage,
)
from foms.services.erp_display import _ensure_dict
from foms.services.orders.confirm_drawing_gate import (
    confirm_exit_block,
    revision_in_flight_block,
)
from foms.services.orders.final_drawing_gate import final_drawing_block
from foms.services.orders.gate_helpers import idempotency_receipt_exists
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order


def start_production(req: OrderRequest, *, release_hold: bool, idempotency_key: str | None) -> bool:
    """제작을 시작한다. 이미 생산 단계라 제작 회차만 열었으면 True, 고객 컨펌에서 넘어왔으면 False.

    Raises:
        Refused: 지금은 시작할 수 없다.
    """
    sd = _ensure_dict(req.order.structured_data)
    hold_was_active = _hold_active(sd)[0]
    run_only = req.order.erp_stage_code in ("생산", "PRODUCTION")
    # 같은 키로 다시 온 요청은 이미 바뀐 주문에 걸리지 않도록 검사하지 않는다.
    if not idempotency_receipt_exists(req.db, req.user_id, _POLICY_PRODUCTION_START, idempotency_key):
        if run_only:
            _check_waiting(req, sd, release_hold)
        else:
            _check_confirm(req, sd, release_hold)
    if run_only:
        _open_run(req, release_hold, hold_was_active, idempotency_key)
    else:
        _leave_confirm(req, release_hold, hold_was_active, idempotency_key)
    return run_only


def _check_waiting(req: OrderRequest, sd: dict[str, Any], release_hold: bool) -> None:
    """생산 단계의 제작 대기 주문을 살핀다. 이미 제작 중이면 회차가 둘이 되므로 관리자도 건너뛰지 못한다."""
    if _current_production_run(req.db, req.order_id) is not None:
        raise Refused(*wrong_stage("이미 제작 중인 주문이에요."))
    req.check(_hold_block_response(sd, release_hold), "HOLD_ACTIVE")
    req.check(_drawing_block_response(req.db, req.order, sd, revision_in_flight_block), "DRAWING_STATUS")


def _check_confirm(req: OrderRequest, sd: dict[str, Any], release_hold: bool) -> None:
    """고객 컨펌 단계인지, 보류 · 컨펌 할 일 · 도면 확정 · 최종 도면이 모두 끝났는지 차례로 살핀다."""
    if req.order.erp_stage_code not in ("고객컨펌", "CONFIRM"):
        req.check(wrong_stage("제작 대기일 때만 제작을 시작할 수 있어요."), "INVALID_STAGE")
    req.check(_hold_block_response(sd, release_hold), "HOLD_ACTIVE")
    req.check(_stage_quest_block(sd, "CONFIRM", "고객컨펌", require_quest=True), "QUEST_INCOMPLETE")
    req.check(_drawing_block_response(req.db, req.order, sd, confirm_exit_block), "DRAWING_STATUS")
    req.check(_final_drawing_refusal(req.order, sd), "FINAL_DRAWING_PENDING")


def _final_drawing_refusal(order: Order, sd: dict[str, Any]) -> tuple[dict[str, Any], int] | None:
    """최종 도면을 다 올리지 않았으면 409 답, 아니면 None."""
    block = final_drawing_block(order, sd=sd)
    if block is None:
        return None
    return {"success": False, "code": block.code, "message": block.reason,
            "drawing_status": block.drawing_status}, 409


def _open_run(req: OrderRequest, release_hold: bool, hold_was_active: bool, idempotency_key: str | None) -> None:
    """단계는 그대로 두고 제작 회차를 연다."""

    def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        _apply_start_side_effects(sess, orders[0], req.user, req.user_id, release_hold, hold_was_active)
        sess.add(started_event(req.order_id, req.user_id))
        return {req.order_id: [f"ORDER_DETAIL:{req.order_id}", "ORDERS_INDEX"]}

    try:
        execute_order_mutation(
            req.db, actor_user_id=req.user_id, policy_id=_POLICY_PRODUCTION_START, order_ids=[req.order_id],
            scope_hash=_scope_hash("PRODUCTION_START", req.order_id), request_hash=_request_hash(req.body),
            idempotency_key=idempotency_key, mutation=_mutate)
    except RevisionError as exc:
        raise Refused(*_transition_error_response(exc), undo=True) from exc
    req.record_override("", "")


def _leave_confirm(req: OrderRequest, release_hold: bool, hold_was_active: bool, idempotency_key: str | None) -> None:
    """고객 컨펌 단계의 주문을 생산으로 옮기고 제작 회차를 연다."""
    drawing_skipped = "DRAWING_STATUS" in req.skipped or "FINAL_DRAWING_PENDING" in req.skipped
    result = req.move_to_production("PRODUCTION_START", req.from_stage, idempotency_key,
                                    drawing_gate_waived=drawing_skipped)
    if not result.replayed:
        _apply_start_side_effects(req.db, req.order, req.user, req.user_id, release_hold, hold_was_active)
    req.record_override(req.from_stage, "PRODUCTION")
