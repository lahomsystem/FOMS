"""폰 출고 화면 '내 주문 | 전체' — 누가 어느 화면부터 보나(설계서 ``docs/specs/2026-12-03-mobile-shipment-my-schedule_SPEC.md`` §4.3 · §6 ④).

사장님 답 4 "팀마다 다르게"(§8.1, 글자 그대로가 규칙의 전부):

- 영업팀(실측 포함)은 '내 주문', CS · 회계 · 출고팀 · 관리자는 '전체'부터 본다. 둘 다 탭으로 바꿔 본다.
- 시공팀 · 프리랜서는 늘 자기 것 — '내 주문' 고정, 탭 없음.
- '내 작업만 보기'(전역 쿠키 · ``?mine=1``)를 켜 둔 분은 '내 주문'부터.
- 전환은 출고 화면에만 — 탭 · 화면 안 링크는 ``ship_view`` 만 쓰고 ``mine`` 을 쓰지 않는다(``erp-mine-only.js`` 는 ``mine``
  값이 든 링크를 누를 때만 전역 쿠키를 바꾼다). 서버는 ``ship_view`` 를 지금 ``mine_only`` 로 바꿔 넣어 패널 거르기 · 캐시 열쇠를 그대로 탄다.
- 마지막 고른 것을 기억하지 않는다 — 쿠키 · 저장 없음. 주소에 ``ship_view`` 가 없으면 늘 처음 값.

'내 주문' 판정은 지금 그대로(``mine_only`` → ``is_order_related_to_user`` 팀별 범위). 이 모듈은 어느 화면인지만 정한다(쿼리 0 · 요청 문맥 없음).

답에 없는 경우는 지금 동작 그대로 둔다:

- 위 표에 없는 팀(도면팀 · 생산팀 등)은 ③ 화면 그대로 — 탭 없이 '전체' 하루 출고표, '내 작업만 보기'는 지금처럼.
- 날짜를 집어 들어온 주소(``?date=`` · 기간, 시공일 바뀜 알림 링크 등)에 ``ship_view`` 가 없으면 지금처럼 그날 출고표('전체').
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from foms.services.orders.order_mutation_policy import normalize_team, team_has_capability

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
