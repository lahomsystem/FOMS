"""AS 화면의 주소."""

from __future__ import annotations

import time
from typing import Any

from flask import Response, g, make_response, redirect, render_template, request, url_for

from foms.areas.as_board.queries.page_orders import board_orders, dialect_name_of, only_mine
from foms.areas.as_board.schemas.page_values import PER_PAGE, PageAsk, read_page_ask
from foms.areas.as_board.service.page_list import PageList, load_page_list
from foms.areas.as_board.service.page_move import find_move, map_address
from foms.areas.as_board.service.rows import apply_as_dashboard_row_display_fields
from foms.core.auth import login_required
from foms.core.company import current_company
from foms.core.db import get_db
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, phase
from foms.services.common.erp_mine_filter import erp_mine_only_from_request
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.geocode_config import KAKAO_JS_API_KEY
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.erp_display import get_today_kst
from foms.services.erp_permissions import can_edit_erp
from foms.services.feature_flags import is_mobile_v2_shell, resolve_shell_variant_cached
from foms.web.cs import as_installer_page as _as_installer_page

PAGE_ENDPOINT = 'erp_as_page.erp_as_dashboard'


@login_required
def erp_as_dashboard():
    """AS 화면. 거르고 검색한 AS 주문을 탭마다 한 쪽씩 보여 준다."""
    if (_inst := _as_installer_page.installer_phone_response()) is not None:  # AS 담당 기사님 폰은 새 AS 탭만
        return _inst
    db = get_db()
    ask = read_page_ask(request)
    if ask.filters.open_map:
        return redirect(url_for('erp_map.map_view', **map_address(ask.bucket)))

    current_user = getattr(g, 'current_user', None)
    dialect_name = dialect_name_of(db)
    base_query = board_orders(db, partner=partner_filter_value(request), status_filter=ask.filters.status_filter)
    mine_only = erp_mine_only_from_request(request)
    if mine_only and current_user:
        base_query = only_mine(base_query, current_user)

    move = find_move(base_query, ask, mine_only=mine_only, dialect_name=dialect_name)
    if move is not None:
        return redirect(url_for(PAGE_ENDPOINT, **move))

    board = load_page_list(base_query, ask, dialect_name=dialect_name)
    mobile_v2_active = is_mobile_v2_shell(resolve_shell_variant_cached(current_user.id if current_user else None))
    with phase("row_display"):
        # 프리랜서에게는 줄이 가리키는 다른 주문(기준 일정 · 전달 배정의 기준 실측 주문)도 읽을 수 있는 것만 보인다.
        drift_banner = apply_as_dashboard_row_display_fields(
            board.rows, db, mobile_v2_active=mobile_v2_active, viewer=current_user
        )
    return _draw_page(
        **_asked_values(ask),
        **_list_values(board),
        **_viewer_values(current_user),
        erp_mine_only=mine_only,
        drift_banner=drift_banner,
    )


def _asked_values(ask: PageAsk) -> dict[str, Any]:
    """화면이 고른 값을 다시 보여 줄 때 쓰는 값."""
    return {
        'status_filter': ask.filters.status_filter,
        'search_q': ask.filters.search_q,
        'selected_date': ask.filters.selected_date,
        'sort_dir': ask.sort_dir,
        'sort_key': ask.sort_key,
        'as_tab': ask.filters.tab,
        'billing_filter': ask.filters.billing,
        'compact_search_q': ask.compact_q,
    }


def _list_values(board: PageList) -> dict[str, Any]:
    """줄과 건수, 쪽 번호."""
    return {
        'rows': board.rows,
        'as_tab_counts': board.as_tab_counts,
        'as_incomplete_summary': board.as_incomplete_summary,
        'as_bucket': board.as_bucket,
        'page': board.page,
        'per_page': PER_PAGE,
        'total_pages': board.total_pages,
        'total_orders': board.total_orders,
    }


def _viewer_values(user: Any) -> dict[str, Any]:
    """보는 사람에 따라 달라지는 값. AS 사진은 시공팀에게 보이지 않는다."""
    return {
        'brands': brand_marks(),
        'can_edit_erp': can_edit_erp(user),
        'can_view_as_photos': not (user and (user.team or '').strip() == 'CONSTRUCTION'),
    }


def brand_marks() -> list[dict[str, str]]:
    """발주사 칸에 이름 대신 로고를 보일 우리 브랜드. 로고는 주소로 바꿔 둔다."""
    return [
        {'code': brand.code, 'label': brand.label, 'logo_url': url_for('static', filename=brand.logo)}
        for brand in current_company().brands
    ]


def _pc_table_values() -> dict[str, Any]:
    """폰에서 PC 표를 늦게 받을 때 쓰는 값.

    폰에는 PC 표를 빼고 보낸다. 창이 768 이상으로 넓어지면 화면이 같은 주소에 as_pc_table=1 을 붙여 다시 받고,
    그때는 창 너비와 상관없이 표를 그린다.
    """
    kept = {k: v for k, v in request.args.items(multi=False) if k not in ('as_pc_table', 'foms_shell', 'view')}
    return {
        'as_force_pc_table': request.args.get('as_pc_table') == '1',
        'as_pc_table_src': url_for(PAGE_ENDPOINT, **kept, as_pc_table='1', foms_shell='fragment'),
    }


def _draw_page(**values: Any) -> Response:
    """화면이나 조각을 그리고, 그리는 데 걸린 시간을 머리글에 적는다."""
    template_name = 'as_board/fragment.html' if wants_erp_shell_tab_body(request) else 'as_board/page.html'
    values |= _pc_table_values()
    started = time.perf_counter()
    body = render_template(
        template_name,
        **values,
        # 일정찾기 지도 창에서 쓴다. layout_head 는 이 값이 있을 때만 지도 서버에 미리 연결한다.
        kakao_js_key=KAKAO_JS_API_KEY,
        # 폰 날짜 칸의 '오늘' 과 'N일 지남' 기준일. 스크립트도 기기 시계를 믿지 않고 이 값으로 다시 그린다.
        as_today_iso=get_today_kst().isoformat(),
    )
    render_ms = (time.perf_counter() - started) * 1000.0
    response = make_response(body)
    apply_erp_shell_fragment_headers(response, request)
    apply_ept_b7_render_headers(response, route_id="erp_as_dashboard", render_ms=render_ms)
    return response
