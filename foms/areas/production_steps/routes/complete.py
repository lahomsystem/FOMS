"""주문의 제작을 마치는 주소."""

from __future__ import annotations

from flask import request, session

from foms.areas.production_base.service.complete_order import complete_production
from foms.areas.production_base.service.part_access import (
    COMPLETE_LEAD_ONLY_MESSAGE,
    can_complete_order,
)
from foms.areas.production_steps.queries.orders import audit_production
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]


@login_required
@production_steps_edit_required
@lead_or_admin_required(COMPLETE_LEAD_ONLY_MESSAGE, allow=can_complete_order)
def api_production_complete(order_id: int):
    """제작을 마쳐 시공 대기로 넘긴다. 검수까지 끝난 주문만 되고, 검수 파트 계정도 누를 수 있다."""
    body = request.get_json(silent=True) or {}
    user_id = session.get("user_id")
    return complete_production(get_db(), order_id, get_user_by_id(user_id), user_id, body, idempotency_key_of(body),
                               audit=audit_production, route="erp_orders_production.api_production_complete")


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_production.api_production_complete": api_production_complete}
