"""제작 시작을 취소해 제작 대기로 되돌린다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.order_write_helpers import (
    _current_production_run,
    _supersede_production_run,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_CANCEL
from foms.areas.production_steps.service.order_changes import _apply_cancel_side_effects
from foms.areas.production_steps.service.order_request import (
    OrderRequest,
    Refused,
    wrong_stage,
)
from foms.services.orders.gate_helpers import idempotency_receipt_exists
from models import Order


def cancel_start(req: OrderRequest, *, reason: str, idempotency_key: str | None) -> None:
    """열린 제작 회차를 닫는다. 주문은 생산 단계에 그대로 있고, 보류 중이어도 취소할 수 있다.

    Raises:
        Refused: 제작 중이 아니거나, 다른 사람이 먼저 바꿨거나, 같은 키로 다른 내용을 보냈다.
    """
    if not idempotency_receipt_exists(req.db, req.user_id, _POLICY_PRODUCTION_CANCEL, idempotency_key):
        _check_started(req)

    def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        run_id = _supersede_production_run(_current_production_run(sess, req.order_id))
        _apply_cancel_side_effects(sess, orders[0], req.user, req.user_id, reason, run_id)
        return {req.order_id: [f"ORDER_DETAIL:{req.order_id}", "ORDERS_INDEX"]}

    req.change(_POLICY_PRODUCTION_CANCEL, "PRODUCTION_CANCEL", idempotency_key, _mutate)
    req.record_override("", "")  # 단계를 옮기지 않으므로 앞뒤 단계를 비워 적는다


def _check_started(req: OrderRequest) -> None:
    """제작 중이 아니면 거절한다. 닫을 회차가 없으면 관리자도 건너뛰지 못한다."""
    if req.order.erp_stage_code not in ("생산", "PRODUCTION"):
        req.check(wrong_stage("제작 중일 때만 제작 시작을 취소할 수 있어요."), "INVALID_STAGE")
    if _current_production_run(req.db, req.order_id) is None:
        raise Refused(*wrong_stage("제작 시작 전 주문은 취소할 수 없어요."))
