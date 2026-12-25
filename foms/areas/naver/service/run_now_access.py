"""지금 모으기 단추를 누를 수 있는 사람인지 가린다."""

from __future__ import annotations

from typing import Any

from foms.services.auth.partner_scope import is_partner_user
from foms.services.orders.order_mutation_policy import normalize_team

#: "지금 수집" 을 팀 자격으로 누를 수 있는 팀(``foms/web/auth/routes.py`` ``TEAMS`` 값).
RUN_NOW_TEAMS = ("CS",)
_TEAM_CAPABLE_ROLES = ("STAFF", "MANAGER")


def can_run_ingest_now(user: Any) -> bool:
    """이 사용자가 "지금 수집" 을 누를 수 있나 — ADMIN, 또는 CS 팀의 STAFF · MANAGER.

    Args:
        user: ``g.current_user`` 와 같은 사용자 객체(없으면 ``None``).

    Returns:
        켜진 우리 직원 중 ADMIN 이거나 CS 팀 STAFF · MANAGER 면 True. VIEWER · 협력사 ·
        비활성 · 다른 팀은 False.
    """
    if user is None or getattr(user, "is_active", None) is False or is_partner_user(user):
        return False
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role == "ADMIN":
        return True
    if role not in _TEAM_CAPABLE_ROLES:
        return False
    return normalize_team(getattr(user, "team", None)) in RUN_NOW_TEAMS
