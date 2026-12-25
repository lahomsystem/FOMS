"""협력사의 도면 요청."""

from __future__ import annotations

import copy
import datetime
from typing import Any

from foms.areas.partner_portal.queries.orders import notify_partner_teams
from foms.areas.partner_portal.service.measure_ready import PRE_DRAWING_STAGES, order_drawing_missing
from foms.areas.partner_portal.service.quest_approval import (
    advance_after_approval,
    approve_stage_quest,
    record_quest_approval,
    store_order_doc,
)
from foms.services.audit_writer import normalize_security_detail
from foms.services.auth.partner_scope import partner_can_read_order
from foms.services.erp_policy import get_stage
from foms.services.orders.confirm_drawing_gate import normalize_stage_code
from foms.services.orders.revision import lock_order_row
from models import SecurityLog

_COMMAND = "PARTNER_DRAWING_REQUEST"


class PartnerDrawingRequestError(ValueError):
    """협력사 화면에 그대로 보일 거부 사유. ``status`` 는 HTTP 코드, ``missing`` 은 빠진 것."""

    def __init__(self, message: str, status: int = 409, missing: list[str] | None = None):
        super().__init__(message)
        self.status = status
        self.missing = missing or []


def request_partner_drawing(db, user: Any, order_id: int) -> Any:
    """실측 예정 주문을 도면 단계로 보낸다(호출자가 commit).

    Raises:
        PartnerDrawingRequestError: 주문 없음(404) · 실측 예정이 아님(409) · 조건 모자람(400, ``missing``).
    """
    order = lock_order_row(db, order_id)
    if order is None or not partner_can_read_order(user, order):
        raise PartnerDrawingRequestError("주문을 찾을 수 없습니다.", 404)
    sd = copy.deepcopy(order.structured_data or {})
    stage_code = normalize_stage_code(get_stage(sd))
    if stage_code not in PRE_DRAWING_STAGES:
        raise PartnerDrawingRequestError("이미 도면 단계로 넘어간 주문입니다. 화면을 새로고침해 주세요.")
    missing = order_drawing_missing(order)
    if missing:
        raise PartnerDrawingRequestError("도면을 요청하려면 더 넣어야 할 것이 있습니다.", 400, missing)

    now = datetime.datetime.now()
    approve_stage_quest(sd, stage_code, user, now)
    sd.setdefault("assignments", {})["owner_team"] = "DRAWING"
    record_quest_approval(db, order, user, stage_code, "협력사 실측 끝 · 도면 요청")
    order.measurement_completed = True
    store_order_doc(order, sd, now)
    db.add(SecurityLog(
        user_id=user.id,
        message=f"협력사 도면 요청(실측 끝): #{order.id}",
        action="PARTNER_DRAWING_REQUESTED",
        target_type="order",
        target_id=order.id,
        detail=normalize_security_detail({"partner_org_id": order.partner_org_id}),
    ))
    body = {"order_id": order.id, "partner_drawing_request": True}
    advance_after_approval(db, order, user, command=_COMMAND, body=body, now=now,
                           reason="실측 완료 — 협력사 도면 요청")
    customer = ((sd.get("parties") or {}).get("customer") or {}).get("name") or order.customer_name or ""
    head = f"[{(sd.get('partner_intake') or {}).get('partner_name') or '협력사'}] 주문 #{order.id} ({customer})"
    notify_partner_teams(db, user, order.id, (
        ("DRAWING", f"{head} 실측 끝 — 도면을 요청했습니다. 도면 작업을 시작해 주세요."),
        ("CS", f"{head} 실측 끝 — 도면 단계로 넘어갔습니다(확인용)."),
    ), title="협력사 도면 요청")
    return order
