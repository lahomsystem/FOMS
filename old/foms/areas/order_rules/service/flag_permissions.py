"""주문에 붙는 표시를 누가 바꿀 수 있는지 가린다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.service.policy import team_has_capability

#: 역할만으로 통과하는 집합. MANAGER 는 여기 없다 — 팀이 CS 일 때만 통과한다.
ORDER_FLAG_ALLOWED_ROLES = frozenset({"ADMIN"})

#: 팀으로 통과하는 집합.
ORDER_FLAG_ALLOWED_TEAMS = frozenset({"CS"})

#: 2공장 계약만 넓힌 집합. 영업이 견적 공급자·계좌를 직접 고른다.
FACTORY2_FLAG_ALLOWED_TEAMS = frozenset({"CS", "SALES"})


def _can_toggle(user: Any, teams: frozenset[str]) -> bool:
    if not user:
        return False
    role = (getattr(user, "role", None) or "").strip().upper()
    if role == "VIEWER":
        return False
    if role in ORDER_FLAG_ALLOWED_ROLES:
        return True
    return team_has_capability(getattr(user, "team", None), teams)


def can_toggle_order_flags(user: Any) -> bool:
    """이미 있는 주문의 2공장·지방주문 체크박스를 바꿀 수 있는지 판정한다.

    새 주문을 만드는 경로(주문 마법사·신규 등록)는 이 판정을 쓰지 않는다 —
    접수할 때 값을 정하는 것까지 막으면 등록을 못 하기 때문이다.
    """
    return _can_toggle(user, ORDER_FLAG_ALLOWED_TEAMS)


def can_toggle_factory2_flag(user: Any) -> bool:
    """이미 있는 주문의 2공장 계약 체크박스를 바꿀 수 있는지 판정한다."""
    return _can_toggle(user, FACTORY2_FLAG_ALLOWED_TEAMS)
