"""협력사에 보여 줄 주문 진행 이력 — DB 읽고 쓰기."""

from __future__ import annotations

from models import Order, User


def _partner_names(db, order: Order, user_ids: set[int]) -> dict[int, str]:
    """이 주문 협력사 직원만 이름을 돌려준다(그 밖은 우리 직원 — 이름을 내지 않는다)."""
    if not user_ids or not order.partner_org_id:
        return {}
    rows = (
        db.query(User.id, User.name)
        .filter(User.id.in_(user_ids), User.partner_org_id == order.partner_org_id)
        .all()
    )
    return {uid: name for uid, name in rows}
