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
    """수집 **운영** 손잡이(수집 상태·지금 수집·소급 수집·전체 다시 읽기) 자격.

    이력 **열람**(:func:`_can_view_history`)과 갈라 둔다. 열람은 회계팀·영업팀까지
    열렸지만 이 손잡이들의 라우트는 여전히 ``role_required(["ADMIN"])`` 다 —
    한쪽만 넓히면 열린 버튼이 403 을 받는다.

    Returns:
        현재 사용자가 ADMIN 이면 True.
    """
    user = getattr(g, "current_user", None)
    return bool(user) and str(getattr(user, "role", "") or "").upper() == "ADMIN"


def _viewer_is_freelancer() -> bool:
    """지금 사용자가 켜진 프리랜서 영업인가(2026-11-11 사용자 결정 — 네이버 **이력만** 연다).

    회사 영업과 같게 이력 탭을 보고('내 담당만' 기본 켜짐 · 꺼서 다른 이름으로도 찾기 —
    고객이 주문자 아닌 다른 네이버 아이디로 추가 결제하는 일이 있다), 원본 보기(읽기 전용)도
    연다. 처리 탭 · 처리 단추 · 실패 띠 · 수집 손잡이는 주지 않는다 — 문지기
    (:mod:`foms.services.auth.freelancer_screens.naver_history`)가 처리 라우트를 막고, 화면은
    그 길을 그리지 않는다.

    Returns:
        켜진 프리랜서면 True(요청 안에서는 설정을 한 번만 읽는다).
    """
    user = getattr(g, "current_user", None)
    return bool(user) and is_freelancer_user(user)


def _can_view_history() -> bool:
    """전체 이력 탭을 볼 수 있는가 — ADMIN + 회계팀·영업팀(2026-09-07 사용자 결정).

    처음에는 수집 관리 화면과 같은 기준(ADMIN 전용)이었다. 수집 이력·상태 집계·실패
    사유가 ``naver_ingest_dashboard`` 의 ADMIN 자료였기 때문이다. 그런데 그 탭이 "네이버
    주문이 지금 어떤 상태인가"를 되짚는 **유일한 자리**라, 정산을 대조하는 회계팀과 자기
    주문을 좇는 영업팀이 관리자를 거쳐야만 볼 수 있었다.

    넓힌 것은 **열람뿐**이다. 수집 상태 카드·지금 수집·소급 수집·전체 다시 읽기는
    :func:`_is_ingest_admin` 이 그대로 ADMIN 으로 묶는다(그 라우트들이 ADMIN 전용이다).

    판정 모양은 정산 게이트(:func:`foms.services.settlement_channel_access.
    is_accounting_or_admin`)와 같다 — ADMIN 통과, MANAGER/STAFF 는 team 으로, VIEWER·
    비활성은 거부. team 은 ``MEASURE``→``SALES`` 정규화를 거친다(레거시 실측 팀 값).

    Returns:
        이력 탭을 열 수 있으면 True.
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
    """``?tab=`` 을 읽어 유효한 탭 이름으로 정규화한다.

    없어진 탭(``place``·``claim``)은 처리 탭으로 흡수한다 — 열린 탭·북마크가 빈 화면으로
    떨어지지 않게. 그 주소가 뜻하던 갈래는 :func:`_active_filter` 가 같은 인자에서 다시
    읽어 필터로 되살린다.

    모르는 값은 조용히 기본 탭으로 떨어뜨린다 — 주소를 손으로 고쳐도 화면이 죽지 않는다.
    볼 권한이 없는 탭도 같은 자리로 떨어진다(403 대신 기본 탭 — 나머지 작업은 계속 된다).
    삭제된 대조 탭(``?tab=gap``, 2026-09-29)의 옛 북마크도 이 규칙으로 처리 탭이 된다.

    Returns:
        ``work``·``all`` 중 하나.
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
    """``?f=`` 를 읽어 유효한 필터 이름으로 정규화한다.

    옛 주소(``?tab=place``·``?tab=claim``)는 탭이 사라졌어도 **그 뜻대로** 필터를 정한다.
    모르는 값은 조용히 ``all`` 로 떨어뜨린다(주소를 손으로 고쳐도 목록이 비지 않는다).

    Returns:
        :data:`WORKBENCH_FILTERS` 중 하나.
    """
    legacy = (request.args.get("tab") or "").strip().lower()
    if legacy in LEGACY_TAB_FILTERS:
        return LEGACY_TAB_FILTERS[legacy]
    raw = (request.args.get("f") or "").strip().lower()
    return raw if raw in WORKBENCH_FILTERS else "all"
