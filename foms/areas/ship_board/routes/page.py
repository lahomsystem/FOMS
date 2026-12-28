"""출고 일정판 화면의 주소."""

import time
from urllib.parse import quote

from flask import g, make_response, render_template, request, url_for

from foms.areas.ship_assign.service.order_days import extract_dashboard_target_dates
from foms.areas.ship_board.schemas.filters import parse_shipment_dashboard_filters
from foms.areas.ship_board.service.list_download import (
    build_shipment_xlsx,
    export_file_names,
)
from foms.areas.ship_board.service.page_context import (
    PhonePart,
    build_context,
    read_partner_requests,
)
from foms.areas.ship_board.service.page_panel import PanelPart, build_panel
from foms.areas.ship_board.service.page_phone import (
    build_ship_phone,
    pc_table_args,
    recommend_rows,
)
from foms.areas.ship_board.service.page_rows import RowsPart, build_rows
from foms.areas.ship_board.service.page_scope import PageAsk, read_page_ask
from foms.areas.ship_board.service.page_tablet import build_tablet
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    wants_erp_shell_tab_body,
)
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.erp_display import get_today_kst

#: 화면 껍데기가 붙이는 표식. 다른 주소를 만들 때 옮기지 않는다.
_SHELL_ARGS = ('ship_pc_table', 'foms_shell', 'view')


@login_required
def erp_shipment_dashboard():
    """날마다 나갈 시공과 AS 를 보는 출고 일정판. 주소에 ``export=xlsx`` 가 있으면 같은 줄을 엑셀로 준다."""
    db = get_db()
    ask = _page_ask()
    panel = build_panel(db, ask)
    rows = build_rows(db, ask, panel)
    tablet = build_tablet(rows, panel.crew, ask.day)
    phone = _phone_part(db, ask, panel, rows)
    if request.args.get('export') == 'xlsx':
        return _shipment_xlsx_response(tablet.cards or rows.rows, ask.day, ask.span, dict(rows.hoped))
    requests = read_partner_requests(db, ask, rows)
    started = time.perf_counter()
    context = build_context(db, ask, panel, rows, tablet=tablet, phone=phone, requests=requests)
    return _page_response(context, started)


def _page_ask() -> PageAsk:
    """이 요청이 볼 것."""
    user = getattr(g, 'current_user', None)
    today = get_today_kst()
    return read_page_ask(
        user, today, parse_shipment_dashboard_filters(request, user, today), partner_org=partner_filter_value(request),
        view_arg=request.args.get('ship_view'), pc_table_only=request.args.get('ship_pc_table') == '1')


def _phone_part(db, ask: PageAsk, panel: PanelPart, rows: RowsPart) -> PhonePart:
    """휴대폰이 받을 값과 화면이 이어 갈 주소. 휴대폰 화면이 아니면 화면 자료는 만들지 않는다."""
    table_args = pc_table_args(ask, _asked_args(*_SHELL_ARGS))
    return PhonePart(
        recommend_rows=recommend_rows(ask, rows),
        pc_table_url=_board_url(table_args, ship_pc_table='1', foms_shell='fragment'),
        excel_url=_board_url(_asked_args(*_SHELL_ARGS, 'export'), export='xlsx'),
        screen=build_ship_phone(db, ask, panel, rows) if ask.phone_v2 else None)


def _asked_args(*dropped: str) -> dict[str, str]:
    """지금 주소의 값에서 ``dropped`` 를 뺀 것."""
    return {name: value for name, value in request.args.items(multi=False) if name not in dropped}


def _board_url(args: dict[str, str], **extra: str) -> str:
    """출고 일정판 주소."""
    return url_for('erp_shipment_page.erp_shipment_dashboard', **args, **extra)


def _page_response(context: dict, started: float):
    """온 화면이나 화면 조각을 그린 답. 그리는 데 걸린 시간을 머리글에 적는다."""
    template = 'ship_board/fragment.html' if wants_erp_shell_tab_body(request) else 'ship_board/page.html'
    response = make_response(render_template(template, **context))
    render_ms = (time.perf_counter() - started) * 1000.0
    apply_erp_shell_fragment_headers(response, request)
    apply_ept_b7_render_headers(response, route_id="erp_shipment_dashboard", render_ms=render_ms)
    return response


def _shipment_xlsx_response(rows: list, day: str | None, span: tuple | None, pending_days: dict):
    """출고 엑셀 응답. 기간 보기면 줄마다 기간 안 첫 일정 날(협력사 확정 대기 줄은 희망일)."""
    def _day_of(order) -> str:
        if day:
            return day
        if span is None:  # 전체 검색 — 가장 가까운 날
            found = getattr(order, 'search_days', None)
            return found[0]['day'] if found else ''
        lo, hi = span or ('', '')
        dates = sorted(str(d) for d in extract_dashboard_target_dates(order) if lo <= str(d) <= hi)
        return dates[0] if dates else str(pending_days.get(order, '') or lo)

    if day:
        korean, ascii_name = export_file_names(day)
    elif span:
        korean, ascii_name = export_file_names(*span)
    else:
        korean, ascii_name = '출고_검색결과.xlsx', 'shipment-search.xlsx'
    response = make_response(build_shipment_xlsx(rows, _day_of))
    response.mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers['Content-Disposition'] = (
        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(korean, safe='')}"
    )
    response.headers['Cache-Control'] = 'private, no-store'
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment_page.erp_shipment_dashboard": erp_shipment_dashboard,
}
