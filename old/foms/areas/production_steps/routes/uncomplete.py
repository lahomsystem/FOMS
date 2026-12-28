"""제작 완료를 취소하는 주소."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.part_access import UNCOMPLETE_LEAD_ONLY_MESSAGE
from foms.areas.production_base.service.rework_sheets import ReworkPick
from foms.areas.production_steps.routes.order_request import answer_order_request
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.areas.production_steps.service.order_request import OrderRequest
from foms.areas.production_steps.service.uncomplete import cancel_completion
from foms.core.auth import login_required


@login_required
@production_steps_edit_required
@lead_or_admin_required(UNCOMPLETE_LEAD_ONLY_MESSAGE)
def api_production_uncomplete(order_id: int):
    """제작 완료를 취소해 제작 중으로 되돌린다. 도면을 골라 보내면 그 도면만 되돌린다."""
    return answer_order_request(order_id, route="erp_orders_production.api_production_uncomplete", lock=False,
                                read=_read, work=cancel_completion, answer=_answer)


def _read(body: dict[str, Any]) -> dict[str, Any]:
    return {"idempotency_key": idempotency_key_of(body)}


def _answer(_req: OrderRequest, pick: ReworkPick | None) -> dict[str, Any]:
    message = "완료를 취소했어요. (제작 중 복귀)"
    if pick is not None:
        message = f"도면 {len(pick.entries)}장의 완료를 취소했어요. 검수만 다시 해요."
    return {"success": True, "message": message, "new_status": "PRODUCTION"}


NEW_VIEWS = {"erp_orders_production.api_production_uncomplete": api_production_uncomplete}
