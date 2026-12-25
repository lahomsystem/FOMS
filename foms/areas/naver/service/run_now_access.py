""""지금 수집" 단추를 누를 수 있는 사람인지 가린다."""

from __future__ import annotations

from typing import Any

from foms.services.auth.partner_scope import is_partner_user
from foms.services.orders.order_mutation_policy import normalize_team

#: 관리자가 아니어도 "지금 수집" 을 누를 수 있는 팀. 값은 ``foms/web/auth/routes.py`` 의 ``TEAMS`` 를 따른다.
RUN_NOW_TEAMS = ("CS",)
_TEAM_CAPABLE_ROLES = ("STAFF", "MANAGER")


def can_run_ingest_now(user: Any) -> bool:
    """이 사용자가 "지금 수집" 을 누를 수 있는지.

    Args:
        user: ``g.current_user`` 와 같은 사용자 객체(없으면 ``None``).

    Returns:
        ADMIN 이거나 CS 팀의 STAFF · MANAGER 면 True. VIEWER, 다른 팀, 협력사, 사용이 중지된
        계정은 False.
    """
    if user is None or getattr(user, "is_active", None) is False or is_partner_user(user):
        return False
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role == "ADMIN":
        return True
    if role not in _TEAM_CAPABLE_ROLES:
        return False
    return normalize_team(getattr(user, "team", None)) in RUN_NOW_TEAMS
