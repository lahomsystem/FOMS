"""주문에 붙는 표시를 누가 바꿀 수 있는지 가린다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.service.policy import team_has_capability

#: 역할만으로 통과하는 집합. MANAGER 는 여기 없다 — 팀이 CS 일 때만 통과한다.
ORDER_FLAG_ALLOWED_ROLES = frozenset({"ADMIN"})

#: 팀으로 통과하는 집합. ``CS`` = 라홈팀/하우드팀 (foms/web/auth/routes.py ``TEAMS``).
ORDER_FLAG_ALLOWED_TEAMS = frozenset({"CS"})

#: 라홈시스템 계약만 넓힌 집합. 영업이 견적 공급자·계좌를 직접 고른다(2026-10-01).
FACTORY2_FLAG_ALLOWED_TEAMS = frozenset({"CS", "SALES"})


def can_toggle_order_flags(user: Any) -> bool:
    """기존 주문의 라홈시스템·지방주문 체크박스를 바꿀 수 있는지 판정한다.

    신규 주문 생성 경로(주문 마법사·신규 등록)는 이 게이트를 쓰지 않는다 —
    접수 단계에서 값을 정하는 것 자체를 막으면 등록 업무가 막히기 때문이다.

    :param user: 현재 사용자(``role``·``team`` 속성). ``None`` 이면 거부.
    :return: 관리자(ADMIN)이거나 CS(라홈팀/하우드팀) 소속이면 ``True``.
    """
    if not user:
        return False
    role = (getattr(user, "role", None) or "").strip().upper()
    if role == "VIEWER":
        return False
    if role in ORDER_FLAG_ALLOWED_ROLES:
        return True
    return team_has_capability(getattr(user, "team", None), ORDER_FLAG_ALLOWED_TEAMS)


def can_toggle_factory2_flag(user: Any) -> bool:
    """기존 주문의 라홈시스템 계약 체크박스를 바꿀 수 있는지 판정한다.

    :param user: 현재 사용자(``role``·``team`` 속성). ``None`` 이면 거부.
    :return: 관리자(ADMIN)이거나 CS·영업(SALES) 소속이면 ``True``.
    """
    if not user:
        return False
    role = (getattr(user, "role", None) or "").strip().upper()
    if role == "VIEWER":
        return False
    if role in ORDER_FLAG_ALLOWED_ROLES:
        return True
    return team_has_capability(getattr(user, "team", None), FACTORY2_FLAG_ALLOWED_TEAMS)
