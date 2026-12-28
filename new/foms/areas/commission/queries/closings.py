"""내 수수료 화면에 보일 요즘 마감 줄을 DB 에서 읽는다."""

from __future__ import annotations

from models import SalesCommissionClosing


def recent_closings(db, user_id: int) -> list[SalesCommissionClosing]:
    """한 프리랜서의 마감(최근 달 먼저) — 프리랜서 한 명은 한 해 12줄 남짓이라 한 번에 읽는다."""
    return (db.query(SalesCommissionClosing).filter(SalesCommissionClosing.user_id == user_id)
            .order_by(SalesCommissionClosing.month.desc(), SalesCommissionClosing.id.desc()).all())
