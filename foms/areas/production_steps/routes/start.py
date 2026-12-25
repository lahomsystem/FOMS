"""제작을 시작하는 주소."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.part_access import START_LEAD_ONLY_MESSAGE
from foms.areas.production_steps.routes.order_request import answer_order_request
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.areas.production_steps.service.order_request import OrderRequest
from foms.areas.production_steps.service.start import start_production
from foms.core.auth import login_required


@login_required
@production_steps_edit_required
@lead_or_admin_required(START_LEAD_ONLY_MESSAGE)
def api_production_start(order_id: int):
    """제작 대기 주문의 제작을 시작한다. 본문의 ``release_hold`` 가 참이면 보류를 풀고 시작한다."""
    return answer_order_request(order_id, route="erp_orders_production.api_production_start", lock=True,
                                read=_read, work=start_production, answer=_answer)


def _read(body: dict[str, Any]) -> dict[str, Any]:
    return {"release_hold": body.get("release_hold") is True, "idempotency_key": idempotency_key_of(body)}


def _answer(req: OrderRequest, run_started: bool) -> dict[str, Any]:
    floor_alarm.flush(req.db)  # 저장이 끝난 뒤에 보내야 되돌린 일이 알람으로 나가지 않는다
    done = {"success": True, "message": "제작이 시작됐어요.", "new_status": "PRODUCTION"}
    return {**done, "run_started": True} if run_started else done


NEW_VIEWS = {"erp_orders_production.api_production_start": api_production_start}
