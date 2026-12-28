"""생산 일을 할 수 있는 사람과 생산 변경을 확인할 수 있는 사람을 가린다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.home_access import (
    can_view_production_home_as_team,
)
from foms.services.orders.order_mutation_policy import team_has_capability

#: 생산 일을 할 수 있는 팀. 관리자는 팀과 상관없이 할 수 있다.
PRODUCTION_WRITE_TEAMS: tuple[str, ...] = ("PRODUCTION",)

#: 생산 일을 막을 때(403)의 글. 화면의 오류 줄에 그대로 나온다.
PRODUCTION_WRITE_DENIED_MESSAGE = "생산 일은 관리자와 생산팀만 할 수 있어요. 이 화면은 보기만 돼요."

#: [확인했어요]를 막을 때(403)의 글.
PRODUCTION_ACK_DENIED_MESSAGE = "생산 화면을 볼 수 있는 사람만 확인할 수 있어요."


def can_write_production(user: Any) -> bool:
    """생산 일(공정 체크 · 제작 시작과 완료 · 보류 · 불량 · 도면 카드 등)을 할 수 있는지. 관리자와 생산팀만 참이다.

    로그인하지 않았거나 꺼진 계정, 협력사, 조회 전용(VIEWER) 계정은 거짓이다. 변경 확인은 :func:`can_ack_production_change` 로 본다.
    """
    if user is None or getattr(user, "is_active", None) is False:
        return False
    if getattr(user, "partner_org_id", None) is not None:
        return False
    role = str(getattr(user, "role", None) or "").strip().upper()
    if role == "ADMIN":
        return True
    if role == "VIEWER":
        return False
    return team_has_capability(getattr(user, "team", None), PRODUCTION_WRITE_TEAMS)


def can_ack_production_change(user: Any) -> bool:
    """생산 변경의 [확인했어요]를 누를 수 있는지. 관리자와 생산 화면을 볼 수 있는 팀이면 참이다.

    확인은 주문을 바꾸지 않고 그 사람의 확인 기록만 남기므로 생산팀이 아니어도 된다. 로그인하지 않았거나 꺼진 계정, 협력사, 조회 전용
    (VIEWER) 계정과, 첫 화면을 보기만 하는 팀 없는 직원은 거짓이다.
    """
    if user is None or getattr(user, "is_active", None) is False:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() == "VIEWER":
        return False
    return can_view_production_home_as_team(user)
