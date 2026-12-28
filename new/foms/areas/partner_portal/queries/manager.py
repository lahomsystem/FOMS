"""협력사 주문의 담당자와 연락처 — DB 읽고 쓰기."""

from __future__ import annotations

from models import User


def org_member_choices(db, org_id: int) -> list[User]:
    """담당으로 고를 수 있는 같은 회사 활성 직원."""
    return (
        db.query(User)
        .filter(User.partner_org_id == org_id, User.is_active.is_(True))
        .order_by(User.name)
        .all()
    )
