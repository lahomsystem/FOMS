"""수수료 설정에 이름을 보이고 새로 고를 계정을 읽는다."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.sales_commission.settings import FREELANCER_ROLES
from models import User


def users_by_id(db: Any, user_ids: Collection[int]) -> dict[int, User]:
    if not user_ids:
        return {}
    return {u.id: u for u in db.query(User).filter(User.id.in_(list(user_ids))).all()}


def sales_staff(db: Any) -> list[User]:
    """프리랜서로 고를 수 있는, 켜진 영업팀 계정. 이름 순."""
    staff = db.query(User).filter(User.is_active.is_(True), User.role.in_(tuple(FREELANCER_ROLES)),
                                  User.partner_org_id.is_(None)).order_by(User.name).all()
    return [u for u in staff if normalize_team(u.team) == "SALES"]
