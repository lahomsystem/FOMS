"""'내 할 일'을 켰는지, 누구에게 보이는지."""

from __future__ import annotations

from typing import Any

from foms.core.auth import is_accounting_or_admin
from foms.services.feature_flags import env_bool
from foms.services.orders.order_mutation_policy import normalize_team

__all__ = ["answers_pay", "enabled", "has_orders", "is_admin", "shown_to"]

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

    영업팀 · 회계팀 · 관리자에게만 보인다. 협력사 계정과 쉬는 계정은 뺀다.
    """
    return has_orders(user) or answers_pay(user)


def has_orders(user: Any) -> bool:
    """주문을 맡아 이 창에서 챙기는 사람인지: 영업팀과 관리자. 실측팀은 영업팀으로 본다."""
    return _is_staff(user) and (is_admin(user) or normalize_team(getattr(user, "team", None)) == _SALES_TEAM)


def answers_pay(user: Any) -> bool:
    """기사님의 시공비 문의에 답하는 사람인지: 회계팀과 관리자. 시공비 화면을 여는 사람과 같다."""
    return _is_staff(user) and is_accounting_or_admin(user)


def _is_staff(user: Any) -> bool:
    """스위치를 켰고, 쉬는 계정이나 협력사 계정이 아닌지."""
    if not enabled() or user is None:
        return False
    return bool(getattr(user, "is_active", False)) and getattr(user, "partner_org_id", None) is None
