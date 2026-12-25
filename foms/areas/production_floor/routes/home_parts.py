"""생산 첫 화면에서 도면 카드 판을 그리는 데 쓰는 값."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from flask import request

from foms.areas.production_base.service.drawing_notes_read import pen_config
from foms.areas.production_base.service.part_access import (
    VIEW_PART,
    VIEW_SUB,
    part_account_parts,
)
from foms.areas.production_base.service.part_board import (
    build_part_board,
    part_sync_cursor,
    resolve_board_part,
)
from foms.areas.production_base.service.part_constants import (
    PART_CUT,
    production_parts_label,
)
from foms.areas.production_base.service.sync_blocks import DONE_BLOCK
from foms.areas.production_floor.routes.home_flow import (
    FLOW_TABS,
    PARTS_TAB_MODES,
    flow_tab,
    flow_view,
)
from foms.areas.production_floor.service.part_screen import morning_chip
from foms.services.feature_flags import wants_wide_only_surfaces


def _pick_board(db, user, tab: str, mode: str, surface: bool, days, *, marks, today, door) -> tuple[Optional[dict], dict]:
    """그릴 판과 '내 공정' · '작업 중' 값을 고른다. 판을 그리지 않는 화면이면 판이 None.

    날짜 탭에서 판을 그리는 것은 파트 계정의 폰뿐이다. 태블릿은 파트 계정도 줄 목록을 먼저 보고 [도면으로 보기]로 판을 연다.
    """
    if tab in FLOW_TABS:
        return flow_tab(db, user, tab, days['all_rows'], marks, today)
    no_flow = {'my_steps': None, 'crew': None}
    on_phone = tab == 'date' and mode == VIEW_PART and door is None
    if not (days['panes'] and surface and (on_phone or tab == 'parts')):
        return None, no_flow
    board = build_part_board(db, user, days, part=request.args.get('part'), marks=marks, today=today,
                             factory=request.args.get('factory'))
    return board, no_flow


def _board_config(user, board: dict, name: str, today: datetime.date, door) -> dict[str, Any]:
    """판을 움직이는 스크립트가 읽을 설정. 펜 기록이 꺼졌으면 펜 칸이, 태블릿이 아니면 ``flow`` 칸이 없다."""
    return {
        'mode': board['mode'], 'part': board['part'], 'label': board['part_label'], 'writable': board['writable'],
        'view_only': board.get('view_only', False),
        'verb': '자름' if board['part'] == PART_CUT else board['part_label'], 'me': name,
        'basic': board['basic'],
        'me_id': getattr(user, 'id', None),
        'today': today.isoformat(),  # 기기 시계 대신 서버의 한국 날짜로 "어제부터"를 셈한다
        'done_block': DONE_BLOCK,  # 제작 완료에 성공하면 그 주문 카드에 그릴 칸
        **pen_config(user),
        **({'flow': flow_view(door)} if door else {}),
    }


def _part_screen(db, user, tab: str, mode: str, surface: bool, days, *, marks=None, today: datetime.date,
                 full: bool = False, door=None) -> dict:
    """도면 카드 판의 템플릿 값 — 판 · 스크립트 설정 · 아침 칩 · 위 줄 제목 · 탭 줄.

    ``days`` 는 그릴 장만 담은 묶음 ``{'panes': [고른 장], 'all_rows': 모든 줄}`` 이다. 아침 칩은 파트 계정이 전체 페이지
    (``full``)를 열 때만 센다. 첫 받아 오기 기준 시각은 표시 줄을 읽기 전에 잡아야 그사이 바뀐 것을 놓치지 않는다.
    """
    since = part_sync_cursor()
    board, extra = _pick_board(db, user, tab, mode, surface, days, marks=marks, today=today, door=door)
    name = getattr(user, 'name', None) or getattr(user, 'username', '') or ''
    config = _board_config(user, board, name, today, door) if board is not None else None
    chip = None
    if board is not None and full and mode == VIEW_PART and tab in ('date', 'parts'):
        chip = morning_chip(db, user, tuple(p['key'] for p in board['parts']), full_rows_of(days), today)
    return {
        'part_board': board,
        'part_config': config,
        'part_since': since if board is not None else None,
        'part_morning': chip,
        'parts_link': _parts_link(mode, user, surface, door),
        'hide_steps_tab': mode == VIEW_PART,
        'part_title': _home_title(mode, user, board, name) if surface else None,
        'nav_part': _nav_part(mode, user, board),
        'flow': flow_view(door), **extra,
    }


def _parts_link(mode: str, user, surface: bool, door) -> str | bool:
    """[도면으로 보기]가 열 판의 파트. 파트 계정은 태블릿에서 내 파트, 관리자 · 반장 · 읽기 전용은 재단, 그 밖은 False(단추 없음)."""
    if mode == VIEW_PART:
        return (resolve_board_part(user, request.args.get('part'))[1] or False) if door else False
    return PART_CUT if surface and mode in PARTS_TAB_MODES and wants_wide_only_surfaces() else False


def _nav_part(mode: str, user, board) -> str | None:
    """여러 파트 계정이 고른 파트. 위 탭과 [다시 받기]가 주소에 실어, 다른 탭에 갔다 와도 고른 파트가 남는다.

    판이 있으면 판이 고른 파트, 없으면 주소의 ``part`` 가 내 파트일 때만. 파트가 하나이거나 없는 계정은 None.
    """
    if mode != VIEW_PART:
        return None
    if board is not None:
        return board['part'] if board.get('pick') else None
    mine = part_account_parts(user)
    asked = str(request.args.get('part') or '').strip().lower()
    return asked if len(mine) > 1 and asked in mine else None


def _home_title(mode: str, user, board, name: str):
    """위 줄 큰 제목 (역할, 이름). 파트 계정은 파트 이름, 반장은 '반장'이 붙고 그 밖은 None(제목 "생산")."""
    if mode == VIEW_PART:
        role = _title_parts(board) if board is not None else production_parts_label(part_account_parts(user))
        return (role, name) if role else None
    return ('반장', name) if mode == VIEW_SUB else None


def _title_parts(board: dict) -> str:
    """위 줄 큰 제목의 파트 이름. 파트가 여럿이면 "재단 · 엣지"처럼 잇는다."""
    if board.get('pick'):
        return production_parts_label([p['key'] for p in board['parts']]) or board['part_label']
    return board['part_label']


def full_rows_of(days) -> list:
    """아침 칩이 세는 줄. 모든 줄이 없으면 그릴 장의 만들 것만 센다."""
    if days.get('all_rows') is not None:
        return days['all_rows']
    return [row for pane in days.get('panes') or [] for row in pane.get('make_rows') or []]
