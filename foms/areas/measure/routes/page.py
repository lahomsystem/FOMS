"""실측 현황 화면의 주소."""

from __future__ import annotations

import datetime
import time

from flask import make_response, redirect, render_template, request, url_for

from foms.areas.measure.schemas.filters import MeasurementDashboardFilters, parse_measurement_dashboard_filters
from foms.areas.measure.schemas.look import Look
from foms.areas.measure.service.screen import build_screen
from foms.core.auth import current_user, login_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db
from foms.services.common.dashboard_cache import format_slice_observations
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_mine_filter import erp_mine_only_from_request
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.feature_flags import (
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_mobile_width_surfaces,
    wants_wide_viewport_surfaces,
)

__all__ = ["NEW_VIEWS"]


@login_required
def erp_measurement_dashboard():
    """실측 현황 화면. ``?view=fragment`` 처럼 탭 안에서 부르면 가운데 조각만 준다."""
    today = get_today_kst()
    filters = parse_measurement_dashboard_filters(request, today)
    if filters.open_map:
        return redirect(url_for(
            'erp_map.map_view',
            date=filters.selected_date, status='ALL', dashboard='measurement', q=filters.search_q,
        ))
    screen = build_screen(get_db(), _read_look(filters, today))
    template = (
        'measurement/partials/dashboard_fragment.html' if wants_erp_shell_tab_body(request)
        else 'measurement/dashboard.html'
    )
    started = time.perf_counter()
    response = make_response(render_template(template, **screen))
    apply_ept_b7_render_headers(
        response, route_id="erp_measurement_dashboard", render_ms=(time.perf_counter() - started) * 1000,
    )
    slices = format_slice_observations()
    if slices:
        response.headers["X-FOMS-DASH-SLICES"] = slices
    apply_erp_shell_fragment_headers(response, request)
    return response


def _read_look(filters: MeasurementDashboardFilters, today: datetime.date) -> Look:
    user = current_user()
    phone_shell = is_mobile_v2_shell(resolve_shell_variant_cached(user.id if user else None))
    return Look(
        filters=filters,
        today=today,
        user=user,
        mine=erp_mine_only_from_request(request) and user,
        partner_org=partner_filter_value(request),
        focus_order_id=request.args.get('focus_order', type=int),
        # 휴대폰 틀은 PC 표의 펼친 줄과 태블릿 카드를 그리지 않는다.
        wide=wants_wide_viewport_surfaces() or not phone_shell,
        phone=phone_shell and wants_mobile_width_surfaces(),
    )


NEW_VIEWS = {"erp_measurement_dashboard.erp_measurement_dashboard": erp_measurement_dashboard}
