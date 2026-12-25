"""home_access.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.services.orders.order_mutation_policy import team_has_capability

#: 팀 없이도 보기만 하는 직원 역할(관리자는 팀과 상관없이 본다). 협력사(PARTNER) · 그 밖의 역할 글자는 넓히지 않는다.
TEAMLESS_VIEW_ROLES = ("STAFF", "MANAGER", "VIEWER")

#: 생산 첫 화면 주소(라우트 ``erp_production_page.erp_production_home``, 시험이 url_for 와 같은지 본다).
PRODUCTION_HOME_PATH = "/erp/production/home"

#: 볼 수 있는 팀(능력 이름 — 별칭 팀도 ``team_has_capability`` 가 같이 판정한다). 도면 · 시공 · 출고는 2026-11-21 더함(§9-1).
PRODUCTION_HOME_TEAMS = ("CS", "SALES", "PRODUCTION", "DRAWING", "CONSTRUCTION", "SHIPMENT")

#: 이 문지기(:func:`can_view_production_home`)가 지키는 보기 화면 주소 앞부분 — 첫 화면 · 전체 화면 작업 시트 · 도면 카드 그림.
#: 시공팀 화면 이동 제한(``foms/platform/http.py`` ``_erp_construction_team_restrict``)이 이 주소들만 열어 준다(그 밖 /erp/ 주소는 출고로).
PRODUCTION_VIEW_PATH_PREFIXES = (
    PRODUCTION_HOME_PATH,
    "/erp/production/sheet/",
    "/erp/production/parts/thumb/",
)


def can_view_production_home_as_team(user: Any) -> bool:
    """관리자이거나 보는 팀(CS · 회계 별칭 · 영업 · 실측 별칭 · 생산 · 도면 · 시공 · 출고)이면 True. 협력사 · 로그인 없음 · 팀 없음은 False.

    [확인했어요](``write_access.can_ack_production_change``)가 이것을 본다 — 팀 없는 계정은 보기만 하고 확인 단추는 없다(§4).
    """
    if not user or getattr(user, "partner_org_id", None) is not None:
        return False
    return getattr(user, "role", None) == "ADMIN" or team_has_capability(
        getattr(user, "team", None), PRODUCTION_HOME_TEAMS
    )


def _is_teamless_staff(user: Any) -> bool:
    """협력사가 아니고 팀 값이 빈(``None`` · 빈 글 · 공백) 직원 역할(:data:`TEAMLESS_VIEW_ROLES`) 계정인지."""
    if getattr(user, "partner_org_id", None) is not None:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() not in TEAMLESS_VIEW_ROLES:
        return False
    return not str(getattr(user, "team", None) or "").strip()


def can_view_production_home(user: Any) -> bool:
    """생산 첫 화면을 볼 수 있는지 — 관리자 · 보는 팀(:func:`can_view_production_home_as_team`) 또는 팀 없는 직원(보기만, §4).

    협력사 계정 · 로그인 없음 · 목록 밖 팀 글자는 False.
    """
    if not user:
        return False
    return can_view_production_home_as_team(user) or _is_teamless_staff(user)
