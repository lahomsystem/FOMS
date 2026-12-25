"""협력사가 보는 출고 일정 — DB 읽고 쓰기."""

from __future__ import annotations

from models import Order


def _base(db, org_id: int):
    """그 회사의 살아 있는 주문(지운 것 · 초안 제외)."""
    return db.query(Order).filter(Order.active_filter(), Order.partner_org_id == org_id)
