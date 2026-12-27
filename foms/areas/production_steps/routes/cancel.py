"""제작 시작을 취소하는 주소."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.part_access import CANCEL_LEAD_ONLY_MESSAGE
from foms.areas.production_steps.routes.order_request import answer_order_request
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.areas.production_steps.service.cancel import cancel_start
from foms.areas.production_steps.service.order_request import OrderRequest
from foms.core.auth import login_required

__all__ = ["NEW_VIEWS"]


@login_required
@production_steps_edit_required
@lead_or_admin_required(CANCEL_LEAD_ONLY_MESSAGE)
def api_production_cancel(order_id: int):
    """제작 시작을 취소해 제작 대기로 되돌린다. 본문은 ``{reason?, idempotency_key?}``."""
    return answer_order_request(order_id, route="erp_orders_production.api_production_cancel", lock=False,
                                read=_read, work=cancel_start, answer=_answer)


def _read(body: dict[str, Any]) -> dict[str, Any]:
    reason = body.get("reason")
    return {"reason": reason.strip() if isinstance(reason, str) else "", "idempotency_key": idempotency_key_of(body)}


def _answer(req: OrderRequest, _result: None) -> dict[str, Any]:
    floor_alarm.flush(req.db)  # 저장이 끝난 뒤에 보내야 되돌린 일이 알람으로 나가지 않는다
    return {"success": True, "message": "제작을 취소했어요. (제작 대기 복귀)", "new_status": "PRODUCTION"}


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_production.api_production_cancel": api_production_cancel}
