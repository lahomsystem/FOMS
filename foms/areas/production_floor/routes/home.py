"""생산 첫 화면. 전체 페이지, 탭 몸통, 날짜 한 장, '남은 공정' 판 하나, 위 탭 숫자를 같은 자료로 답한다."""

from __future__ import annotations

import datetime
import re
import time
from typing import Any

from flask import jsonify, make_response, render_template, request

from foms.areas.production_base.service.defect_board_read import defect_screen
from foms.areas.production_base.service.home_scope import production_home_mine_only
from foms.areas.production_base.service.home_step_panel import parse_step_order
from foms.areas.production_base.service.lang import EN
from foms.areas.production_base.service.materials_card import user_may_use
from foms.areas.production_base.service.pc_view import attach_pc_inbox
from foms.areas.production_base.service.production_change_alerts import (
    collect_production_tombstones,
)
from foms.areas.production_base.service.production_home_changes import (
    DONE_ALL_VALUE,
    production_home_attach_change_by,
    production_home_changes_view,
)
from foms.areas.production_base.service.production_home_read_model import (
    production_home_counts,
    production_home_groups,
    production_home_step_queues,
)
from foms.areas.production_floor.routes.home_ask import (
    COUNTS_VIEW,
    PANEL_VIEW,
    HomeAsk,
    read_home_ask,
)
from foms.areas.production_floor.routes.home_days import (
    HomeDays,
    HomeRows,
    attach_row_texts,
    read_home_days,
    read_home_rows,
)
from foms.areas.production_floor.routes.home_flow import (
    counts_view_flow,
    flow_counts,
    pc_sheet_open_part,
)
from foms.areas.production_floor.routes.home_parts import part_screen
from foms.areas.production_floor.routes.home_steps import (
    with_step_confirm,
    step_panel_response,
    step_panel_screen,
)
from foms.areas.production_floor.service.lang_date import localize_date
from foms.areas.remake.service.remake_rows import remake_screen
from foms.core.auth import login_required
from foms.core.clock import get_today_kst
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    wants_erp_shell_tab_body,
)

#: 날짜 한 장만 보낼 때의 머리글 — 받은 장의 열쇠. 스크립트가 고른 날과 같은지 본다.
DAY_PANE_HEADER = 'X-FOMS-HOME-DAY'

#: 서버의 오늘(KST). 날짜 한 장과 숫자 답에 싣는다. 스크립트가 화면을 그린 뒤 날이 바뀌었는지 본다.
TODAY_HEADER = 'X-FOMS-HOME-TODAY'

#: 같은 화면인지 견줄 때(ETag) 빼는 값. 그릴 때마다 바뀌는 받아 오기 기준 시각과 PC [고치기] 단추의 서버 시각이다.
#: 단추 시각이 옛것으로 남아도, 스크립트가 처음 본 때부터 흐른 시간을 더하므로 맞는다.
_ETAG_VOLATILE = re.compile(rb' data-(?:pp-since|foms-prod-edit-now)="[^"]*"')


def _counts_response(db, user, rows: list, partner_org: str, door=None):
    """위 탭 숫자만 보낸다. 화면과 같은 줄 · 같은 취소 주문으로 세고 템플릿은 그리지 않는다. 받아 두지 않는다.

    켜진 프리랜서는 취소 주문도 내 것만 센다. 그러지 않으면 '바뀐 것' 숫자로 남의 취소 주문 수가 드러난다.
    """
    tombstones = collect_production_tombstones(db, user, production_home_mine_only(user), partner_org)
    counts = production_home_counts(rows, len(tombstones))
    response = jsonify({'success': True, 'error': None, 'data': {'counts': {
        'making': counts['making'], 'changed': counts['changed'], **counts_view_flow(db, user, rows, door)}}})
    response.headers[TODAY_HEADER] = get_today_kst().isoformat()
    response.headers['Cache-Control'] = 'private, no-store'
    return response


def _day_pane_response(ask: HomeAsk, pane: dict[str, Any], screen: dict[str, Any], today: datetime.date):
    """고른 날의 장 하나만 보낸다."""
    started = time.perf_counter()
    pane_tpl = 'production_floor/partials/home_pc_day_pane.html' if ask.pc_view else 'production_floor/partials/home_day_pane.html'
    response = make_response(render_template(pane_tpl, tab=ask.tab, d=pane, **screen, **ask.flags))
    response.headers[DAY_PANE_HEADER] = pane['key']
    response.headers[TODAY_HEADER] = today.isoformat()
    response.headers['Cache-Control'] = 'no-store'
    apply_ept_b7_render_headers(response, route_id='erp_production_home_day',
                                render_ms=(time.perf_counter() - started) * 1000)
    return response


def _today_label(today: datetime.date) -> str:
    """위 줄의 오늘 글 — "12월 25일 (금)" 꼴."""
    return f"{today.month}월 {today.day}일 ({'월화수목금토일'[today.weekday()]})"


def _read_changes(ask: HomeAsk, rows: list, tombstones: list, today: datetime.date) -> dict[str, Any]:
    """'바뀐 것' · '찾기' · '남은 공정' 탭이 저마다 더 읽는 값. 다른 탭에서는 읽지 않는다."""
    changes = None
    if ask.tab == 'changes':
        changes = production_home_changes_view(ask.db, ask.user, rows, tombstones,
                                               show_all_done=request.args.get('done') == DONE_ALL_VALUE, lang=ask.lang)
    if ask.pc_view:
        attach_pc_inbox(changes, rows)
    if ask.tab == 'all':
        production_home_attach_change_by(ask.db, rows, lang=ask.lang)
    queues = production_home_step_queues(rows, today, ask.lang) if ask.tab == 'steps' else None
    with_step_confirm(ask.db, queues, ask.flags, ask.user)
    return {'changes': changes, 'queues': queues}


def _page_values(ask: HomeAsk, read: HomeRows, home: HomeDays, tombstones: list, inbox: dict[str, Any]) -> dict[str, Any]:
    """전체 페이지와 탭 몸통이 함께 쓰는 템플릿 값."""
    rows, today = read.rows, home.today
    groups = []
    if ask.tab == 'all':
        groups = production_home_groups(rows, today, past_hidden=read.stats['past_hidden'], lang=ask.lang)
    can_act = ask.flags['can_act']
    return {
        'tab': ask.tab,
        'rows': rows,
        'total': read.stats['total'],
        'groups': groups,
        'days': home.days,
        'pane': home.pane,
        'counts': {**production_home_counts(rows, len(tombstones)),
                   **flow_counts(ask.user, rows, home.marks, ask.door, home.wide)},
        **inbox,
        **step_panel_screen(ask.tab, ask.surface, inbox['queues']),
        **defect_screen(ask.db, ask.user, ask.tab, rows, today, scene=home.scene['on'], partner_org=ask.partner_org,
                        can_act=can_act, lang=ask.lang, focus_order=parse_step_order(request.args.get('order'))),
        **remake_screen(ask.db, ask.user, partner_org=ask.partner_org, can_act=can_act, pc_view=ask.pc_view, lang=ask.lang),
        'today_label': _today_label(today),
        'factory_now': home.scene['label'],
        'factory_scene': home.scene['on'],
        'pc_sheet_open': pc_sheet_open_part(ask.tab, ask.pc_view),
        'flag_production_materials': user_may_use(ask.user),
    }


def _page_response(ask: HomeAsk, read: HomeRows, home: HomeDays, screen: dict[str, Any]):
    """전체 페이지, 또는 메뉴에서 넘어올 때 쓰는 탭 몸통을 보낸다.

    취소된 주문은 어느 탭에서든 센다. 그래야 '바뀐 것' 탭 숫자가 그 탭에 실제로 놓이는 장 수와 같다.
    """
    started = time.perf_counter()
    tombstones = collect_production_tombstones(ask.db, ask.user, production_home_mine_only(ask.user), ask.partner_org,
                                               orders=home.gone)
    inbox = _read_changes(ask, read.rows, tombstones, home.today)
    template_name = ('production_floor/partials/home_fragment.html' if wants_erp_shell_tab_body(request)
                     else 'production_floor/home.html')
    values = _page_values(ask, read, home, tombstones, inbox)
    response = make_response(render_template(template_name, **values, **screen, **ask.flags))
    apply_ept_b7_render_headers(response, route_id='erp_production_home', render_ms=(time.perf_counter() - started) * 1000)
    apply_erp_shell_fragment_headers(response, request, etag_ignore=_ETAG_VOLATILE)
    return response


@login_required
def erp_production_home():
    """생산팀 첫 화면. 관리자 · CS · 영업 · 생산 · 도면 · 시공 · 출고가 보고, 협력사는 못 본다. 금액은 싣지 않는다.

    켜진 프리랜서는 자기 주문만 본다. 파트 계정에는 '남은 공정' 탭이 없다. 날짜 탭은 고른 날의 장 하나만 그린다.
    주소의 ``view`` 가 ``counts`` 면 위 탭 숫자, ``panel`` 이면 '남은 공정' 판 하나, ``day`` 면 날짜 한 장만 보낸다.
    """
    ask = read_home_ask()
    read = read_home_rows(ask)
    if ask.view == COUNTS_VIEW:
        return _counts_response(ask.db, ask.user, read.rows, ask.partner_org, ask.door)
    today = get_today_kst()
    attach_row_texts(ask, read, today)
    if ask.view == PANEL_VIEW:
        return step_panel_response(ask.db, ask.tab, ask.surface, read.rows, ask.flags, ask.user)
    home = read_home_days(ask, read, today)
    shown = {'panes': [home.pane] if home.pane is not None else [], 'all_rows': read.rows}
    screen = part_screen(ask.db, ask.user, ask.tab, ask.mode, ask.surface, shown, marks=home.marks, today=today,
                          full=not ask.day_view, door=ask.door)
    if ask.lang == EN:
        localize_date(home.days, home.pane, home.marks, today)
    if ask.day_view:
        return _day_pane_response(ask, home.pane, screen, today)
    return _page_response(ask, read, home, screen)


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_production_page.erp_production_home": erp_production_home}
