"""제작을 마친 주문의 수정 제작을 시작하는 주소."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.part_access import REWORK_LEAD_ONLY_MESSAGE
from foms.areas.production_base.service.rework_sheets import ReworkPick
from foms.areas.production_steps.routes.order_request import answer_order_request
from foms.areas.production_steps.routes.orders_gates import (
    _production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.areas.production_steps.service.order_request import OrderRequest
from foms.areas.production_steps.service.rework import start_rework
from foms.core.auth import login_required


@login_required
@_production_steps_edit_required
@lead_or_admin_required(REWORK_LEAD_ONLY_MESSAGE)
def api_production_rework(order_id: int):
    """수정 제작을 시작한다. 본문은 다시 만들 도면 ``keys`` 나 공정 ``steps``, 그리고 ``reason`` · ``release_hold``."""
    return answer_order_request(order_id, route="erp_orders_production.api_production_rework", lock=True,
                                read=_read, work=start_rework, answer=_answer)


def _read(body: dict[str, Any]) -> dict[str, Any]:
    release_hold = body.get("release_hold") is True
    reason = body.get("reason")
    return {"release_hold": release_hold, "reason": reason.strip() if isinstance(reason, str) else ""}


def _answer(req: OrderRequest, pick: ReworkPick) -> dict[str, Any]:
    floor_alarm.flush(req.db)  # 저장이 끝난 뒤에 보내야 되돌린 일이 알람으로 나가지 않는다
    return {"success": True, "message": pick.message(), "new_status": req.order.status}


NEW_VIEWS = {"erp_orders_production.api_production_rework": api_production_rework}
