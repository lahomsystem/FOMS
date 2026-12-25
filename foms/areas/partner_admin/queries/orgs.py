"""협력사와 협력사 계정을 만들고 켜고 끈다 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import func

from models import Order, PartnerOrg, User


def get_partner_user(db, user_id: Any) -> User | None:
    """협력사 계정만 돌려준다(우리 직원 id 면 None)."""
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None
    return (
        db.query(User)
        .filter(User.id == uid, User.partner_org_id.isnot(None))
        .first()
    )


def list_partner_orgs_with_users(db) -> list[dict[str, Any]]:
    """관리 화면용: 협력사 + 소속 계정 + 주문 수(쿼리 3번, N+1 없음)."""
    orgs = db.query(PartnerOrg).order_by(PartnerOrg.name).all()
    if not orgs:
        return []
    org_ids = [o.id for o in orgs]
    users = (
        db.query(User)
        .filter(User.partner_org_id.in_(org_ids))  # perf-ok: 협력사 수만큼의 작은 id 목록
        .order_by(User.username)
        .all()
    )
    order_counts = dict(
        db.query(Order.partner_org_id, func.count(Order.id))
        # 지운 주문 · 초안은 세지 않는다(운영 화면과 같은 기준).
        .filter(Order.partner_org_id.in_(org_ids), Order.active_filter())  # perf-ok: 부분 색인 ix_orders_partner_org_id
        .group_by(Order.partner_org_id)
        .all()
    )
    by_org: dict[int, list[User]] = {}
    for u in users:
        by_org.setdefault(u.partner_org_id, []).append(u)
    return [
        {
            "org": o,
            "users": by_org.get(o.id, []),
            "order_count": int(order_counts.get(o.id, 0)),
        }
        for o in orgs
    ]


def load_partner_org_names(db, orders: Iterable[Any]) -> dict[int, str]:
    """화면 표식용 ``{partner_org_id: 이름}`` — 협력사 주문이 없으면 쿼리하지 않는다."""
    ids = {getattr(o, "partner_org_id", None) for o in orders}
    ids.discard(None)
    if not ids:
        return {}
    return dict(
        db.query(PartnerOrg.id, PartnerOrg.name).filter(PartnerOrg.id.in_(ids)).all()  # perf-ok: 페이지 안 협력사 id
    )
