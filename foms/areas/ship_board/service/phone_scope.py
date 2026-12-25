"""휴대폰에서 '내 주문'만 볼지 가린다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from foms.services.orders.order_mutation_policy import (
    normalize_team,
    team_has_capability,
)

VIEW_MINE = 'mine'
VIEW_ALL = 'all'

#: 탭 주소 값 — 이 둘 밖의 값은 없는 것으로 본다.
VIEWS: tuple[str, ...] = (VIEW_MINE, VIEW_ALL)

#: 시공팀 · 프리랜서 — 늘 자기 것(탭 없음).
START_FIXED = 'fixed'


@dataclass(frozen=True)
class PhoneScope:
    """폰 출고 화면 범위 — 라우트 · 조각이 같이 읽는다.

    Attributes:
        view: 보는 화면 — ``'mine'``(내 주문 2주 일정표) · ``'all'``(하루 출고표).
        tabs: '내 주문 | 전체' 탭을 보이나.
        mine_only: 서버 거르기(패널 · 목록 · 검색 · 협력사 희망일)에 넣을 값.
        keep: 화면 안 링크 · 폼이 이어 붙일 주소 값(탭 = ``ship_view``, 답에 없는 팀 = 지금처럼 ``mine=1``).
    """

    view: str
    tabs: bool
    mine_only: bool
    keep: dict[str, str] = field(default_factory=dict)


def team_start(user: Any, *, freelancer: bool) -> Optional[str]:
    """사람의 처음 화면 — ``'fixed'``(늘 내 것) · ``'mine'`` · ``'all'``, 답에 없는 팀은 None.

    Args:
        user: 보는 사람(``role`` · ``team``).
        freelancer: 켜진 프리랜서인가(``is_list_freelancer``).

    Returns:
        처음 화면 열쇠 또는 None.
    """
    team = str(getattr(user, 'team', '') or '').strip().upper()
    if freelancer or team == 'CONSTRUCTION':  # 시공팀 강제(erp_mine_only_for_construction)와 같은 판정
        return START_FIXED
    if str(getattr(user, 'role', '') or '').strip().upper() == 'ADMIN':
        return VIEW_ALL
    if normalize_team(team) == 'SALES':  # 실측팀(MEASURE)도 영업팀
        return VIEW_MINE
    if team_has_capability(team, ('CS', 'SHIPMENT')):  # CS · 회계(CS 권한) · 출고팀
        return VIEW_ALL
    return None


def phone_scope(user: Any, *, freelancer: bool, global_mine: bool, view_arg: Optional[str],
                day_arg: bool) -> PhoneScope:
    """이 요청의 폰 출고 화면 범위.

    Args:
        user: 보는 사람.
        freelancer: 켜진 프리랜서인가.
        global_mine: 지금 '내 작업만' 값(``erp_mine_only_for_construction`` — 쿠키 · ``?mine=``, 시공팀 · 프리랜서는 늘 참).
        view_arg: 주소 ``ship_view`` 값(없으면 None).
        day_arg: 주소에 날짜(``date`` 또는 ``date_from`` · ``date_to``)가 있나.

    Returns:
        :class:`PhoneScope`.
    """
    start = team_start(user, freelancer=freelancer)
    if start == START_FIXED:
        return PhoneScope(view=VIEW_MINE, tabs=False, mine_only=True)
    if start is None:
        return PhoneScope(view=VIEW_ALL, tabs=False, mine_only=global_mine,
                          keep={'mine': '1'} if global_mine else {})
    if view_arg in VIEWS:
        view = view_arg
    elif day_arg:
        view = VIEW_ALL
    else:
        view = VIEW_MINE if global_mine else start
    return PhoneScope(view=view, tabs=True, mine_only=view == VIEW_MINE, keep={'ship_view': view})


def table_args(scope: PhoneScope, args: dict[str, str], *, today: str) -> dict[str, str]:
    """폰 [저장]이 늦게 받는 PC 표 주소 값 — 사장님 답 13 "오늘 전체 출고표"(지금과 같은 그림).

    '내 주문' 화면은 오늘 하루 표. 탭이 있는 사람은 '전체' 범위 그대로(빈 ``mine`` 이 쿠키보다 앞선다 — 주소를
    받아 오기만 하고 누르는 링크가 아니라 전역 쿠키는 안 바뀐다). 시공팀 · 프리랜서는 서버가 늘 자기 것으로 거른다.

    Args:
        scope: 이 요청의 범위.
        args: 지금 요청 주소 값(표 받기 · 셸 표식은 뺀 것).
        today: KST 오늘('YYYY-MM-DD').

    Returns:
        표 주소에 넣을 값.
    """
    out = {'date': today} if scope.view == VIEW_MINE else {k: v for k, v in args.items() if k != 'ship_view'}
    if scope.tabs:
        out['mine'] = ''
    return out


__all__ = ['PhoneScope', 'START_FIXED', 'VIEWS', 'VIEW_ALL', 'VIEW_MINE', 'phone_scope', 'table_args', 'team_start']
