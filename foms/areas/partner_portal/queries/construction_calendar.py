"""협력사 시공 달력 한 달 — DB 읽고 쓰기."""

from __future__ import annotations

from models import Order


def _base(db):
    """우리 모바일 홈 달력과 같은 모집단(시공팀 개인 거르기는 없음)."""
    return db.query(Order).filter(Order.dashboard_active_filter(days=60), Order.is_erp_order.is_(True))
