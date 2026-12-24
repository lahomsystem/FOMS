"""'내 할 일'을 켰는지, 누구에게 보이는지."""

from __future__ import annotations

from typing import Any

from foms.services.feature_flags import env_bool
from foms.services.orders.order_mutation_policy import normalize_team

__all__ = ["enabled", "is_admin", "shown_to"]

_SWITCH = "FOMS_MY_TASKS"
_SALES_TEAM = "SALES"


def enabled() -> bool:
    """스위치를 켰는지. 기본은 꺼짐이다."""
    return env_bool(_SWITCH, False)


def is_admin(user: Any) -> bool:
    """관리자인지."""
    return str(getattr(user, "role", None) or "").strip().upper() == "ADMIN"


def shown_to(user: Any) -> bool:
    """이 사람에게 단추와 목록을 보이는지. 조회하지 않는다.

    영업팀과 관리자에게만 보인다. 실측팀은 영업팀으로 본다. 협력사 계정과 쉬는 계정은 뺀다.
    """
    if not enabled() or user is None:
        return False
    if not getattr(user, "is_active", False) or getattr(user, "partner_org_id", None) is not None:
        return False
    return is_admin(user) or normalize_team(getattr(user, "team", None)) == _SALES_TEAM
