"""생산 홈의 탭 고르기와 '내 공정' · '작업 중' 탭의 값."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from flask import g, request, url_for

from foms.areas.production_base.service.defect_board import DEFECTS_TAB, board_on
from foms.areas.production_base.service.factory_scope import board_factory, scene_on
from foms.areas.production_base.service.lang import bound_lang, raw_text
from foms.areas.production_base.service.part_access import (
    VIEW_ADMIN,
    VIEW_PART,
    VIEW_READONLY,
    VIEW_SUB,
    writable_parts,
)
from foms.areas.production_base.service.part_board import board_head, resolve_board_part
from foms.areas.production_base.service.part_board_ctx import (
    board_ctx,
    card_rows,
    fetch_part_marks,
    held_counts,
)
from foms.areas.production_base.service.part_constants import (
    PRODUCTION_PART_KEYS,
    VIEW_ONLY_PARTS,
)
from foms.areas.production_floor.queries.part_screen import (
    drawn_order_ids,
    read_screen_marks,
)
from foms.areas.production_floor.service.crew_board import (
    CREW_ALL,
    build_crew,
    crew_part,
)
from foms.areas.production_floor.service.my_steps import build_my_steps, finished_rows
from foms.areas.production_floor.service.production_home_days import (
    production_home_days,
)
from foms.core.clock import to_utc_naive
from foms.services.feature_flags import (
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_coarse_pointer_surfaces,
    wants_wide_only_surfaces,
)

FLOW_MINE = 'mine'
FLOW_CREW = 'crew'
FLOW_TABS = (FLOW_MINE, FLOW_CREW)

#: 탭 이름. '불량' 탭(``DEFECTS_TAB``)은 스위치가 켜졌을 때만 열리고, 꺼지면 :func:`resolve_home_tab` 이 날짜로 돌린다.
HOME_TABS = ('date', 'steps', 'changes', 'all', 'parts', FLOW_MINE, FLOW_CREW, DEFECTS_TAB)

#: '도면 카드' 화면(?tab=parts)과 '작업 중' 탭을 여는 보기 모드 — 관리자 · 대신 하는 반장 · 읽기 전용.
#: 파트 계정도 태블릿이면 '도면 카드' 화면을 연다. 첫 화면은 반장과 같은 줄 목록이고 판은 [도면으로 보기]로 연다. 폰은 날짜 탭에 판이 있다.
PARTS_TAB_MODES = (VIEW_ADMIN, VIEW_SUB, VIEW_READONLY)

#: 위 탭 숫자를 같은 표시 줄 한 번으로 세는 탭(문 안 전체 페이지만).
COUNTED_TABS = ('date', 'parts', FLOW_MINE, FLOW_CREW)
_HOME_ENDPOINT = 'erp_production_page.erp_production_home'


def tablet_part_surface(user: Any) -> bool:
    """도면 카드 화면의 기기 문— 모바일 v2 셸 + 터치 기기.

    마우스 기기(``foms_ptr=fine``)는 카드를 아예 그리지 않는다(시공 3분할 선례). 보이기는 태블릿 가로 미디어쿼리(parts.css).
    """
    uid = getattr(user, 'id', None)
    return is_mobile_v2_shell(resolve_shell_variant_cached(uid)) and wants_coarse_pointer_surfaces()


def flow_door(mode: str, surface: bool) -> Optional[str]:
    """새 탭 문 — 도면 카드 기기 문 + 긴 변 992 이상(폰 아님, ``foms_scr`` — [도면 카드로 보기]와 같은 문). 파트 계정 = ``mine``,
    반장 · 관리자 · 읽기 전용 = ``crew``, 그 밖(PC · 폰 · 볼 수 없는 사람) = None."""
    if not (surface and wants_wide_only_surfaces()):
        return None
    if mode == VIEW_PART:
        return FLOW_MINE
    return FLOW_CREW if mode in PARTS_TAB_MODES else None


def resolve_home_tab(raw: Any, mode: str, surface: bool, door: Optional[str]) -> str:
    """주소의 탭 → 그릴 탭. 파트 계정의 '남은 공정' · 문 밖의 '도면 카드' · 문 밖 · 남의 새 탭은 날짜로 돌린다.

    파트 계정 태블릿(문 ``mine``)은 '도면 카드' 화면을 연다 — 볼 파트는 판이 정한다(내 파트 밖 ``part=`` 는 내 첫 파트,
    ``resolve_board_part``). 옛 판 주소(탭 없이 ``?part=&order=`` — 작업 시트 공정 줄 · 저장된 링크)도 그 화면으로 그린다.
    """
    tab = raw if raw in HOME_TABS else 'date'
    if tab == 'steps' and mode == VIEW_PART:
        return 'date'
    part_door = mode == VIEW_PART and door == FLOW_MINE
    if raw is None and part_door and request.args.get('part') and request.args.get('order'):
        return 'parts'
    if tab == 'parts' and not ((surface and mode in PARTS_TAB_MODES) or part_door):
        return 'date'
    if tab in FLOW_TABS and tab != door:
        return 'date'
    if tab == DEFECTS_TAB and not board_on():
        return 'date'
    return tab


def pc_sheet_open_part(tab: str, pc_view: bool) -> Optional[str]:
    """PC 날짜 탭에서 바로 열 도면 목록 창의 공정 열쇠 — 없으면 None.

    '남은 공정' 막힘 칸 링크(``?tab=parts&part=<공정>&order=<번호>`` — 태블릿 '도면 카드' 화면과 같은 주소)는 PC 에서 날짜 탭 + 그 줄
    테두리로 그려진다(:func:`resolve_home_tab` · ``production_home_days`` 의 focus). 그 응답에만 공정 열쇠를 돌려준다 — 창 틀
    (``home_pc_sheet.html``)이 싣고 ``foms-production-pc-sheet.js`` 가 테두리 친 줄의 그 공정 칸을 누른 것처럼 연다.

    Args:
        tab: 그릴 탭(:func:`resolve_home_tab` 뒤).
        pc_view: PC(마우스) 꼴 응답인지.

    Returns:
        ``'cut'`` · ``'edge'`` · ``'assemble'`` · ``'inspect'`` 또는 None(보통 날짜 주소 · 다른 탭 · 태블릿 · 모르는 공정 · 주문 번호 없음).
    """
    part = request.args.get('part')
    if not (pc_view and tab == 'date' and request.args.get('tab') == 'parts' and request.args.get('order')):
        return None
    return part if part in PRODUCTION_PART_KEYS else None


def wide_marks(tab: str, door: Optional[str], day_view: bool) -> bool:
    """표시 줄 읽기를 화면 생산 주문 전체로 넓힐지 — 문 안 · 전체 페이지 · 숫자를 세는 탭."""
    return door is not None and not day_view and tab in COUNTED_TABS


def screen_marks(db: Any, tab: str, pane: Optional[dict[str, Any]], rows: list[dict[str, Any]], pc_view: bool,
                 today: datetime.date, *, wide: bool) -> Optional[list[Any]]:
    """칸 아래 이름을 달 줄의 표시 줄을 한 번 읽는다 — 날짜 탭 고른 장 · PC 찾기 탭 생산 줄.

    ``wide``(:func:`wide_marks`)면 같은 한 번을 화면 생산 주문 전체로 넓혀 돌려준다(이름은 고른 장 줄에만 단다) — 날짜 · '도면 카드' 판,
    '내 공정' · '작업 중' 재료, 위 탭 숫자가 같은 줄을 쓴다. 넓히지 않은 '도면 카드' 탭(날 조각)은 판이 그 장 줄을 읽게 None.
    """
    flow = card_rows(rows) if wide else []
    if tab == 'date' and pane is not None:  # 남의 공장 줄(2공장 묶음)도 같은 한 번에 — 판이 그 카드 글을 같은 줄로 그린다
        return read_screen_marks(db, [*(pane.get('make_rows') or []), *(pane.get('elsewhere_rows') or [])], today, more=flow)
    if tab in ('all', 'changes'):  # 찾기 · 바뀐 것 줄 큰 글도 날짜 줄과 같은 판정 — 담당 없으면 '재단 미정'(stage_none · 쿼리 +1)
        read_screen_marks(db, rows, today)
    if wide and tab == FLOW_MINE:  # '오늘 끝낸 것' — 제작 완료 줄 중 오늘 손댄 줄이 있는 주문도 같은 한 번에(하위 질의, 쿼리 +0)
        return fetch_part_marks(db, drawn_order_ids(flow), touched=(r['id'] for r in finished_rows(rows)),
                                since=kst_midnight_utc(today))
    return fetch_part_marks(db, drawn_order_ids(flow)) if wide else None


def kst_midnight_utc(today: datetime.date) -> datetime.datetime:
    """KST 오늘 0시를 UTC naive 로 — 표시 줄 ``updated_at`` 과 견줄 '오늘' 아래 끝(아침 칩과 같은 꼴)."""
    return to_utc_naive(datetime.datetime.combine(today, datetime.time(0, 0)), assume_utc_if_naive=False)


def flow_view(door: Optional[str]) -> Optional[dict[str, str]]:
    """판 설정 · 탭 줄의 ``flow`` — ``{tab: 'mine' 또는 'crew', mine_href: 그 탭 주소}``(문 밖은 None — 판 설정에 키 없음)."""
    if door is None:
        return None
    return {'tab': door, 'mine_href': url_for(_HOME_ENDPOINT, tab=door)}


def flow_counts(user: Any, rows: list[dict[str, Any]], marks: Optional[list[Any]], door: Optional[str],
                counted: bool) -> dict[str, Optional[int]]:
    """위 탭 숫자 ``{mine, crew}`` — 문 밖은 빈 dict(키 없음), 표시 줄을 안 읽은 탭은 None(:func:`wide_marks` 거짓)."""
    if door is None:
        return {}
    if not counted:
        return {'mine': None, 'crew': None}
    factory = board_factory(user, request.args.get('factory'))
    scene = scene_on((r.get('structured_data') or {} for r in rows), factory)
    return held_counts(rows, marks or [], user, factory=factory, scene=scene)


def counts_view_flow(db: Any, user: Any, rows: list[dict[str, Any]], door: Optional[str]) -> dict[str, Optional[int]]:
    """숫자만 받는 길(``?view=counts``)의 ``mine`` · ``crew`` — 문 안이면 화면 생산 주문 표시 줄 한 번(+1), 문 밖은 키 없음."""
    if door is None:
        return {}
    return flow_counts(user, rows, fetch_part_marks(db, drawn_order_ids(card_rows(rows))), door, True)


def _head_part(user: Any, tab: str) -> tuple[str, Optional[str]]:
    """판 머리가 쓸 (보기 모드, 파트). 볼 파트가 없는 사람은 파트가 None."""
    asked = request.args.get('part')
    picked = asked if tab == FLOW_MINE else (None if crew_part(asked) == CREW_ALL else crew_part(asked))
    mode, part = resolve_board_part(user, picked)
    if part in VIEW_ONLY_PARTS and mode == VIEW_PART:
        # 보기만 하는 파트가 머리가 되면 '내 공정'의 다른 파트 카드에서도 [시작 취소][완료]가 사라진다.
        # 여러 파트를 맡아 첫 파트가 보기 전용인 계정이 있어, 일하는 파트가 있으면 그 첫 파트를 머리로 쓴다.
        part = next((p for p in writable_parts(user)), part)
    return mode, part


def _finished_today(tab: str, rows: list[dict[str, Any]], marks: Optional[list[Any]]) -> list[dict[str, Any]]:
    """'내 공정'의 '오늘 끝낸 것' 재료 — 제작 완료 줄 중 오늘 손댄 표시 줄을 읽어 온 주문만."""
    if tab != FLOW_MINE:
        return []
    marked = {int(m.order_id) for m in marks or []}
    return [r for r in finished_rows(rows) if int(r['id']) in marked]


def _mine_values(user: Any, cards: list[dict[str, Any]], ctx: dict[str, Any], strip: Any, today: datetime.date,
                 finished: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """'내 공정' 탭 값. 보기만 하는 파트만 맡은 계정은 None(빈 화면)."""
    mine = build_my_steps(user, cards, ctx, strip, today=today, finished=finished)
    lang = bound_lang(g)  # 영어면 이름에 표지를 단다. 글 조각 바꾸기가 그 이름을 건너뛴다.
    for day in (mine or {}).get('days') or []:
        for order in day.get('orders') or []:
            order['name'] = raw_text(order['name'], lang)
    return mine


def _crew_values(user: Any, cards: list[dict[str, Any]], ctx: dict[str, Any], head: dict[str, Any],
                 today: datetime.date) -> dict[str, Any]:
    """'작업 중' 탭 값. 주소는 모두 여기서 짓는다(템플릿은 주소를 짓지 않는다)."""
    def href(key: str) -> str:
        return url_for(_HOME_ENDPOINT, tab=FLOW_CREW, part=None if key == CREW_ALL else key, factory=head['url_factory'])

    crew = build_crew(user, cards, ctx, part=request.args.get('part'), today=today, href=href)
    lang = bound_lang(g)
    for group in crew.get('people') or []:
        group['name'] = raw_text(group['name'], lang)
    # 2공장 그림이 켜진 관리자의 공장 고르기 — 도면 카드 화면과 같은 꼴
    picked_part = None if crew['part'] == CREW_ALL else crew['part']
    crew['factories'] = [{'key': f, 'href': url_for(_HOME_ENDPOINT, tab=FLOW_CREW, part=picked_part, factory=f)}
                         for f in (1, 2)] if head['factory_pick'] else []
    return crew


def flow_tab(db: Any, user: Any, tab: str, rows: list[dict[str, Any]], marks: Optional[list[Any]],
             today: datetime.date) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    """'내 공정' · '작업 중' 탭의 (판 머리, 템플릿 값 ``{my_steps, crew}``).

    판 머리(:func:`~part_board.board_head`)는 확인 창 · 판 설정 · 스크립트를 싣는 데 쓴다. 카드 맥락은 화면 생산 주문 전체다.
    """
    mode, part = _head_part(user, tab)
    if part is None:
        return None, {'my_steps': None, 'crew': None}
    cards = card_rows(rows)
    finished = _finished_today(tab, rows, marks)
    ctx = board_ctx(db, user, [*cards, *finished], mode=mode, part=part, marks=marks, today=today,
                    factory=request.args.get('factory'), scene_rows=rows)
    head = board_head(user, mode, part, ctx)
    if tab == FLOW_MINE:
        strip = production_home_days(rows, today)['strip']
        return head, {'my_steps': _mine_values(user, cards, ctx, strip, today, finished), 'crew': None}
    return head, {'my_steps': None, 'crew': _crew_values(user, cards, ctx, head, today)}
