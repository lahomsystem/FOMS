"""'회사 지식' 화면 · API 를 여는 사람과 결정할 수 있는 사람."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.knowledge.service.inbox.inbox_bins import ADMIN_WIDE_BINS, BIN_NAMES, owner_decides
from foms.areas.knowledge.service.items.constants import (
    LAYER_APPROVER_TEAMS,
    LAYER_COMMON,
    NAME_APPROVER_TEAM,
    OP_DELETE,
    OP_RETIRE,
    OWNER_ONLY_TYPES,
)
from foms.areas.knowledge.service.items.scope import ROLE_MANAGER, Viewer, viewer_of

#: 화면을 여는 MANAGER 의 팀(층 승인자 팀).
APPROVER_TEAMS: frozenset[str] = frozenset(LAYER_APPROVER_TEAMS.values())


def screen_viewer(user: Any) -> Optional[Viewer]:
    """화면을 열 수 있으면 그 사람의 :class:`Viewer`, 아니면 ``None``.

    Args:
        user: 로그인 사용자(없으면 ``None``).

    Returns:
        켜진 내부 ADMIN 또는 층 승인자 팀 MANAGER 의 Viewer, 그 밖은 ``None``.
    """
    viewer = viewer_of(user)
    if not viewer.internal or viewer.user_id is None:
        return None
    if viewer.is_admin or (viewer.role == ROLE_MANAGER and viewer.team in APPROVER_TEAMS):
        return viewer
    return None


def can_open_screen(user: Any) -> bool:
    """메뉴에 '회사 지식'을 보일지 — :func:`screen_viewer` 와 같은 판정(DB 를 읽지 않는다)."""
    return screen_viewer(user) is not None


def name_approver(viewer: Viewer) -> bool:
    """이름표 칸만 바뀌는 고침을 층 · 유형과 상관없이 결정하는 상담팀장인가(D167 — ADMIN 은 따로 모두)."""
    return viewer.internal and viewer.role == ROLE_MANAGER and viewer.team == NAME_APPROVER_TEAM


def wide_bins(viewer: Viewer) -> frozenset[str]:
    """등급과 상관없이 한꺼번에 승인하는 묶음 — 관리자 ① · ④(D151) · ⑤ 계산기 제품 · 옵션(D192), 상담팀장 ①(D167), 그 밖은 없음
    (등급 A 만). ⑥ 규칙 잇기는 한 장씩이다(카드 다듬기 2단계 1)."""
    if viewer.internal and viewer.is_admin:
        return ADMIN_WIDE_BINS
    return frozenset({BIN_NAMES}) if name_approver(viewer) else frozenset()


def approval_problem(viewer: Viewer, *, op: str, layer: Optional[str],
                     types: Iterable[Optional[str]], label_only: bool = False, merge: bool = False) -> Optional[str]:
    """이 사람이 이 제안을 결정(반영 · 거절)할 수 없는 까닭 — 할 수 있으면 ``None``.

    Args:
        viewer: 결정하는 사람.
        op: 제안 동작.
        layer: 제안의 층(링크면 시작 항목의 층).
        types: 닿는 유형들(링크면 양 끝 유형).
        label_only: 이름표 칸만 바뀌는 고침인가(:func:`.inbox_bins.label_only_change`) — 상담팀장도 결정(D167).
        merge: 합치기 카드인가(:data:`.constants.MERGE_ACTION`) — 이름표만 바뀌어도 늘 사장님(설계 글 2026-11-29 3절).

    Returns:
        정한 글 하나(사람 아님 · 사장님 몫 · 층 승인자 아님) 또는 ``None``.
    """
    types = tuple(types)
    if not viewer.internal or viewer.user_id is None:
        return "켜진 내부 사람 계정만 반영한다"
    if viewer.is_admin:
        return None
    if merge:
        return "사장님(ADMIN)만 정한다 — 합치기"
    if any(owner_decides(op, t) for t in types):
        return "사장님(ADMIN)만 정한다 — 승인 대기 ③ 엇갈림 · 물어볼 것"
    if label_only and name_approver(viewer):
        return None
    if any(t in OWNER_ONLY_TYPES for t in types) or (op in (OP_RETIRE, OP_DELETE) and layer == LAYER_COMMON):
        return "사장님(ADMIN)만 반영한다 — 가격 · 정책 · 사장님 결정 · 공통 바탕 은퇴 · 지우기"
    team = LAYER_APPROVER_TEAMS.get(layer or "")
    if viewer.role == ROLE_MANAGER and team is not None and viewer.team == team:
        return None
    return "이 층 승인자가 아니다"


def approver_layers(viewer: Viewer) -> Optional[tuple[str, ...]]:
    """질의 거르기용 — ``None`` = 모든 층(ADMIN), 아니면 이 사람이 결정하는 층들(빈 묶음 = 없음).

    층 승인자 MANAGER 라도 사장님 몫 유형(:data:`OWNER_ONLY_TYPES`)과 ③ 엇갈림 · 물어볼 것 만들기(:func:`.inbox_bins.owner_decides`)는
    따로 빼야 한다(호출자 몫).
    """
    if not viewer.internal or viewer.user_id is None:
        return ()
    if viewer.is_admin:
        return None
    if viewer.role != ROLE_MANAGER:
        return ()
    return tuple(layer for layer, team in LAYER_APPROVER_TEAMS.items() if team == viewer.team)
