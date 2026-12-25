"""생산 첫 화면의 '남은 공정' 탭 — 오른쪽 판과 [끝] 단추 자리."""

from __future__ import annotations

import time

from flask import abort, g, make_response, render_template, request

from foms.areas.production_base.service.home_step_panel import (
    attach_step_blocks,
    attach_step_confirm,
    attach_step_panels,
    parse_step_order,
    step_confirm_ids,
    step_panel_for,
)
from foms.areas.production_base.service.lang import bound_lang
from foms.areas.production_base.service.part_marks_query import marks_by_order
from foms.areas.production_base.service.production_home_read_model import (
    production_home_step_queues,
)
from foms.areas.production_steps.service.orders import _PRODUCTION_DEFECT_REASONS
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.feature_flags import (
    wants_wide_only_surfaces,
    wants_wide_viewport_surfaces,
)

#: 판 하나만 보낼 때의 머리글 — 받은 판의 주문 번호. 스크립트가 누른 줄과 같은지 본다.
PANEL_HEADER = 'X-FOMS-HOME-PANEL'


def _step_panel_screen(tab: str, surface: bool, queues: dict | None) -> dict:
    """'남은 공정' 탭 오른쪽 판의 템플릿 값. 도면 카드를 그리는 기기이고 창이 넓을 때만 판을 그린다.

    창이 좁아(세로) 뺐으면 생략 표식을 남겨, 가로로 돌리면 화면을 다시 받게 한다. 가로로 돌려도 좁은 폰에는 표식도 없다.
    판은 이미 읽은 줄로 만든다. 주소의 ``order`` 는 판이 있을 때만 읽는다.
    """
    door = tab == 'steps' and surface and queues is not None
    panel = door and wants_wide_viewport_surfaces()
    order = parse_step_order(request.args.get('order')) if panel else None
    pinned = attach_step_panels(queues, order) if panel else None
    return {
        'step_panel': panel,
        'step_panel_omitted': door and not panel and wants_wide_only_surfaces(),
        'step_pin': pinned,
        'step_order': order if pinned else None,
        'defect_reasons': _PRODUCTION_DEFECT_REASONS,
    }


def _attach_step_confirm(db, queues: dict | None, flags: dict, user) -> None:
    """[끝]을 누를 수 없는 줄에 단추 대신 까닭("재단 0/1 · 1장 미완료", "도면 2 고치는 중")을 단다.

    [끝]을 그리는 사람이면 도면이 있고 막히지 않은 줄의 표시 줄을 한 번에 읽는다. 장이 모두 남의 공장인 줄은 그 전에
    "2공장 작업"으로 막는다. [끝]이 없는 사람은 고치는 도면이 있는 줄만 읽는다. 읽을 줄이 없으면 쿼리도 없다.
    """
    if queues is None:
        return
    confirm = bool(flags.get('can_check_steps'))
    if confirm:
        attach_step_blocks(queues, user)
    ids = step_confirm_ids(queues, fix_only=not confirm)
    if ids:
        attach_step_confirm(queues, marks_by_order(db, ids), confirm=confirm)


def _step_panel_response(db, tab: str, surface: bool, rows: list, flags: dict, user):
    """'남은 공정' 판 하나만 보낸다. 볼 수 있는 기기와 단추는 화면 전체를 그릴 때와 같다.

    그 줄이 그사이 다른 공정으로 옮겨 갔거나 판을 그리지 않는 기기면 404. 스크립트가 다시 받으라는 글을 보인다.
    """
    door = tab == 'steps' and surface and wants_wide_viewport_surfaces()
    order = parse_step_order(request.args.get('order')) if door else None
    queues = production_home_step_queues(rows, lang=bound_lang(g)) if door else None
    _attach_step_confirm(db, queues, flags, user)
    panel = step_panel_for(queues, request.args.get('step') or '', order) if door else None
    if panel is None:
        abort(404)
    _t0 = time.perf_counter()
    response = make_response(render_template('production/partials/home_step_panel.html', p=panel,
                                             q={'selected_id': panel['id']}, defect_reasons=_PRODUCTION_DEFECT_REASONS,
                                             **flags))
    response.headers[PANEL_HEADER] = str(panel['id'])
    response.headers['Cache-Control'] = 'no-store'
    apply_ept_b7_render_headers(response, route_id='erp_production_home_panel', render_ms=(time.perf_counter() - _t0) * 1000)
    return response
