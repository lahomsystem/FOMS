"""생산 화면을 볼 수 있는 사람인지 정한다."""

from __future__ import annotations

from typing import Any

from foms.services.orders.order_mutation_policy import team_has_capability

#: 팀이 없어도 보기만 할 수 있는 직원 역할. 협력사(PARTNER)와 그 밖의 역할로 넓히지 않는다.
TEAMLESS_VIEW_ROLES = ("STAFF", "MANAGER", "VIEWER")

#: 생산 첫 화면 주소. 시험이 라우트의 ``url_for`` 와 같은지 본다.
PRODUCTION_HOME_PATH = "/erp/production/home"

#: 생산 화면을 볼 수 있는 팀. 별칭 팀도 ``team_has_capability`` 가 함께 판정한다.
PRODUCTION_HOME_TEAMS = ("CS", "SALES", "PRODUCTION", "DRAWING", "CONSTRUCTION", "SHIPMENT")

#: :func:`can_view_production_home` 이 지키는 화면 주소의 앞부분.
#: 시공팀 화면 이동 제한(``foms/platform/http.py`` ``_erp_construction_team_restrict``)이 이 주소들만 열어 준다.
PRODUCTION_VIEW_PATH_PREFIXES = (
    PRODUCTION_HOME_PATH,
    "/erp/production/sheet/",
    "/erp/production/parts/thumb/",
)


def can_view_production_home_as_team(user: Any) -> bool:
    """관리자이거나 볼 수 있는 팀이면 True. 협력사 · 로그인 없음 · 팀 없음은 False.

    [확인했어요](``write_access.can_ack_production_change``)는 이 판정을 쓴다. 팀 없는 계정은 화면을 보기만 한다.
    """
    if not user or getattr(user, "partner_org_id", None) is not None:
        return False
    return getattr(user, "role", None) == "ADMIN" or team_has_capability(
        getattr(user, "team", None), PRODUCTION_HOME_TEAMS
    )


def _is_teamless_staff(user: Any) -> bool:
    """협력사가 아니고 팀이 빈 직원 역할(:data:`TEAMLESS_VIEW_ROLES`) 계정인지."""
    if getattr(user, "partner_org_id", None) is not None:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() not in TEAMLESS_VIEW_ROLES:
        return False
    return not str(getattr(user, "team", None) or "").strip()


def can_view_production_home(user: Any) -> bool:
    """생산 첫 화면을 볼 수 있는지. 관리자, 볼 수 있는 팀, 팀 없는 직원(보기만)이 본다."""
    if not user:
        return False
    return can_view_production_home_as_team(user) or _is_teamless_staff(user)
