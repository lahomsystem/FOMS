"""보는 사람이 무엇을 볼 수 있고 어느 탭을 골랐는지 읽는다."""

from __future__ import annotations

from flask import g, request

from foms.areas.naver_desk.schemas.labels import (
    HISTORY_VIEW_TEAMS,
    LEGACY_TAB_FILTERS,
    WORKBENCH_FILTERS,
    WORKBENCH_TABS,
    _HISTORY_TEAM_CAPABLE_ROLES,
)
from foms.services.auth.freelancer_scope import is_freelancer_user
from foms.services.orders.order_mutation_policy import normalize_team


def _request_role() -> str:
    """요청 사용자의 DB 역할. 쿠키에 담긴 역할 값은 강등 뒤에도 옛 값이라 쓰지 않는다."""
    user = getattr(g, "current_user", None)
    return (getattr(user, "role", None) or "").strip().upper()


def _is_ingest_admin() -> bool:
    """수집을 관리하는 단추(수집 상태 · 예전 주문 수집 · 전체 다시 읽기)를 볼 수 있는지 답한다.

    전체 내역을 보는 자격(:func:`_can_view_history`)보다 좁다. 이 단추들의 주소는 관리자만 받으므로
    여기만 넓히면 단추를 눌러도 403 이 난다.
    """
    user = getattr(g, "current_user", None)
    return bool(user) and str(getattr(user, "role", "") or "").upper() == "ADMIN"


def _viewer_is_freelancer() -> bool:
    """지금 보는 사람이 사용 중인 프리랜서 영업인지 답한다.

    프리랜서에게는 전체 내역과 읽기 전용 원본 보기만 연다. '내 담당만'은 켜진 채로 시작하지만 끌 수
    있다. 손님이 다른 네이버 아이디로 추가 결제하면 다른 이름으로 찾아야 하기 때문이다. 처리 탭 ·
    처리 단추 · 실패 띠 · 수집 단추는 그리지 않고, 처리 주소는
    :mod:`foms.services.auth.freelancer_screens.naver_history` 가 막는다.

    설정은 요청 하나에 한 번만 읽는다.
    """
    user = getattr(g, "current_user", None)
    return bool(user) and is_freelancer_user(user)


def _can_view_history() -> bool:
    """전체 내역 탭을 볼 수 있는지 답한다. 관리자와 회계팀 · 영업팀 · CS 팀의 직원이 본다.

    네이버 주문이 지금 어떤 상태인지 되짚을 곳이 이 탭뿐이라, 정산을 맞추는 사람과 제 주문을
    살피는 사람에게도 연다. 보는 것만 넓혔고 수집 관리 단추는 :func:`_is_ingest_admin` 이 가린다.

    팀을 볼 수 있는 역할이 아니거나 사용이 멈춘 계정은 볼 수 없다. 옛 팀 이름 ``MEASURE`` 는
    ``SALES`` 로 본다.
    """

    user = getattr(g, "current_user", None)
    if user is None:
        return False
    if not getattr(user, "is_active", True):
        return False
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role == "ADMIN":
        return True
    if role not in _HISTORY_TEAM_CAPABLE_ROLES:
        return False
    return normalize_team(getattr(user, "team", None)) in HISTORY_VIEW_TEAMS


def _active_tab() -> str:
    """``?tab=`` 에서 열 탭 이름(``work`` · ``all``)을 읽는다.

    모르는 이름, 없어진 탭 이름, 볼 자격이 없는 탭은 처리 탭으로 연다. 즐겨찾기 해 둔 옛 주소로
    들어와도 빈 화면이나 403 이 나오지 않게 하려는 것이다. 옛 탭 이름(``place`` · ``claim``)이
    뜻하던 거르기는 :func:`_active_filter` 가 살린다.
    """
    if _viewer_is_freelancer():
        # 프리랜서는 이력 탭만 있다(처리 탭은 남의 수집분 전체 · 처리 단추라 열지 않는다).
        return "all" if _can_view_history() else "work"
    raw = (request.args.get("tab") or "").strip().lower()
    tab = raw if raw in WORKBENCH_TABS else "work"
    if tab == "all" and not _can_view_history():
        return "work"
    return tab


def _active_filter() -> str:
    """``?f=`` 에서 거르기 이름(:data:`WORKBENCH_FILTERS`)을 읽는다. 모르는 값은 ``all`` 이다.

    옛 탭 주소(``?tab=place`` · ``?tab=claim``)로 들어오면 그 탭이 보여 주던 거르기를 고른다.
    """
    legacy = (request.args.get("tab") or "").strip().lower()
    if legacy in LEGACY_TAB_FILTERS:
        return LEGACY_TAB_FILTERS[legacy]
    raw = (request.args.get("f") or "").strip().lower()
    return raw if raw in WORKBENCH_FILTERS else "all"
