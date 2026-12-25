"""협력사 주문 목록 — DB 읽고 쓰기."""

from __future__ import annotations

from sqlalchemy import or_

from models import Order


def _drawing_status(db, order_ids: set[int]) -> dict[int, str]:
    """도면 · 고객컨펌 단계 주문만 도면 상태를 읽는다(주문 데이터 JSONB — 그 단계 주문 몇 건뿐)."""
    if not order_ids:
        return {}
    rows = db.query(Order.id, Order.structured_data).filter(Order.id.in_(order_ids)).all()
    return {r.id: str(r.structured_data.get("drawing_status") or "") if isinstance(r.structured_data, dict) else ""
            for r in rows}


def partner_turn_count(db, org_id: int) -> int:
    """머리 메뉴 "도면 확인 N" — 협력사 차례(보낸 도면 확인 · 고객컨펌 도면 확정, AS 건 열림 제외)."""
    stages = {
        r.id: (r.erp_stage_code or "").upper() for r in db.query(Order.id, Order.erp_stage_code).filter(
            Order.partner_org_id == org_id, Order.active_filter(), Order.erp_stage_code.in_(("CONFIRM", "DRAWING")),
            or_(Order.as_axis_status.is_(None), ~Order.as_axis_status.in_(("RECEIVED", "IN_PROGRESS"))),
        )
    }
    # 고객컨펌 단계에서 다시 보낸 도면(TRANSFERRED)도 협력사 차례 — partner_stage_label 과 같은 규칙.
    wanted = {"CONFIRM": ("CONFIRMED", "TRANSFERRED"), "DRAWING": ("TRANSFERRED",)}
    return sum(1 for oid, status in _drawing_status(db, set(stages)).items() if status in wanted[stages[oid]])
