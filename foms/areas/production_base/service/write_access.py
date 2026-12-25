"""write_access.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.home_access import (
    can_view_production_home_as_team,
)
from foms.services.orders.order_mutation_policy import team_has_capability

#: 생산 쓰기 팀(능력 이름). 관리자(role ADMIN)는 팀과 상관없이 쓴다.
PRODUCTION_WRITE_TEAMS: tuple[str, ...] = ("PRODUCTION",)

#: 쓰기 API 가 막을 때의 글(403) — 화면 오류 줄에 그대로 나온다.
PRODUCTION_WRITE_DENIED_MESSAGE = "생산 일은 관리자와 생산팀만 할 수 있어요. 이 화면은 보기만 돼요."

#: [확인했어요]를 막을 때의 글(403) — 생산 화면을 못 보는 사람 · 조회 전용 · 꺼진 계정.
PRODUCTION_ACK_DENIED_MESSAGE = "생산 화면을 볼 수 있는 사람만 확인할 수 있어요."


def can_write_production(user: Any) -> bool:
    """생산 쓰기(공정 체크 · 제작 시작/완료 · 보류 · 불량 · 파트 카드 …)를 할 수 있는지. 변경 확인은 :func:`can_ack_production_change`.

    Args:
        user: 사용자 객체(None 허용). ``role`` · ``team`` · ``partner_org_id`` · ``is_active`` 를 읽는다.

    Returns:
        활성 · 협력사 아님 · 조회 전용(VIEWER) 아님이고, 관리자이거나 생산 능력 팀이면 True. 그 밖(CS · 회계 · 영업 ·
        도면 · 시공 · 출고 · 팀 없음 · 로그인 없음)은 False.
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
    """[확인했어요](생산 변경 확인, change-ack)를 누를 수 있는지 — 생산 화면을 보는 팀(§13 결정 5).

    확인은 주문을 바꾸지 않고 그 사람의 확인 기록(OrderEvent)만 남긴다. 그래서 쓰기 팀보다 넓다 — CS · 회계 · 영업 · 도면 ·
    시공 · 출고도 자기 '바뀐 것' 을 비운다(기기 무관, PC 보기 전용 포함). 첫 화면을 **보기만** 하는 팀 없는 직원은 넣지 않는다
    (설계서 옛 생산 보드 없애기 §4).

    Args:
        user: 사용자 객체(None 허용). ``role`` · ``team`` · ``partner_org_id`` · ``is_active`` 를 읽는다.

    Returns:
        활성 · 조회 전용(VIEWER) 아님이고
        :func:`~foms.services.production.home_access.can_view_production_home_as_team`(관리자 · 보는 팀)이면 True.
        조회 전용은 정책 엔진이 문지기보다 먼저 막는 규칙(F-01)과 같은 답을 낸다. 협력사 · 팀 없음 · 로그인 없음은 False.
    """
    if user is None or getattr(user, "is_active", None) is False:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() == "VIEWER":
        return False
    return can_view_production_home_as_team(user)
