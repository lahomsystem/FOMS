"""도면 작업판의 주소."""

from __future__ import annotations

import time
from typing import Any

from flask import Response, g, make_response, render_template, request

from foms.areas.drawing_workbench.routes.board import board_b4_for_request
from foms.areas.drawing_workbench.service.list_ask import ListAsk, read_list_ask
from foms.areas.drawing_workbench.service.list_filter import workbench_stats
from foms.areas.drawing_workbench.service.list_page import choose_rows, find_orders
from foms.areas.drawing_workbench.service.list_rows import build_workbench_rows
from foms.areas.drawing_workbench.service.production import attach_progress_lines
from foms.areas.drawing_workbench.service.tablet_pc_same import applies as drawing_tablet_pc_same
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, record_phase
from foms.services.common.erp_mine_filter import erp_mine_only_from_request
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import can_edit_erp, resolve_mine_scope_for_user
from foms.services.feature_flags import is_mobile_v2_shell, resolve_shell_variant_cached
from foms.services.request_utils import get_search_query_arg


@login_required
def erp_drawing_workbench_dashboard() -> Response:
    """도면 작업실 대시보드: 도면 단계 협업 전용 화면(목록형)"""
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    ask = read_list_ask(
        request.args,
        q_raw=get_search_query_arg('q', 'search'),
        mine_only=erp_mine_only_from_request(request),
        partner_org=partner_filter_value(request),
    )
    mine_scope = resolve_mine_scope_for_user(current_user)
    mobile_v2_active = is_mobile_v2_shell(
        resolve_shell_variant_cached(current_user.id if current_user else None)
    )
    found = find_orders(db, current_user, ask, mine_scope)

    started = time.perf_counter()
    rows = build_workbench_rows(
        found.orders,
        db=db,
        current_user=current_user,
        mine_scope=mine_scope,
        mobile_v2_active=mobile_v2_active,
        include_confirmed=ask.include_confirmed,
        as_search_clause=found.as_search_clause,
        production_id_set=found.production_ids,
    )
    record_phase("rows", (time.perf_counter() - started) * 1000)

    started = time.perf_counter()
    stats = workbench_stats(rows, found.queue, found.production_count)
    # 날짜 판은 쪽으로 나누기 전의 줄을 모두 쓴다. 날짜 판을 보는 사람이 아니면 None 이다.
    board_b4 = board_b4_for_request(
        request, current_user, rows, found.orders,
        production_count=found.production_count, orders_query=found.orders_query)
    rows, pagination = choose_rows(rows, ask)
    if ask.production_tab:
        attach_progress_lines(db, rows, {int(o.id): _ensure_dict(o.structured_data) for o in found.orders})
    record_phase("filter_sort", (time.perf_counter() - started) * 1000)
    return _drawn(current_user, ask, rows=rows, stats=stats, pagination=pagination, board_b4=board_b4,
                  production_hidden=found.production_hidden)


def _drawn(current_user: Any, ask: ListAsk, **values: Any) -> Response:
    """화면을 그린다. 셸이 탭만 갈아 끼울 때는 조각을 준다. 그리는 데 걸린 시간을 머리글에 적는다."""
    template_name = (
        'drawing_workbench/workbench_dashboard_fragment.html'
        if wants_erp_shell_tab_body(request)
        else 'drawing_workbench/workbench_dashboard.html'
    )
    # 그리는 시간에 섞이지 않게 먼저 구한다.
    may_edit = can_edit_erp(current_user)
    started = time.perf_counter()
    response = make_response(
        render_template(
            template_name,
            sort_by=ask.sort_raw,
            filters=ask.shown_filters(),
            can_edit_erp=may_edit,
            erp_mine_only=ask.mine_only,
            production_tab=ask.production_tab,
            dw_pc_same=drawing_tablet_pc_same(current_user),
            **values,
        )
    )
    apply_ept_b7_render_headers(
        response,
        route_id="erp_drawing_workbench_dashboard",
        render_ms=(time.perf_counter() - started) * 1000,
    )
    apply_erp_shell_fragment_headers(response, request)
    return response
