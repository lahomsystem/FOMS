"""시공 화면의 주소(PC · 태블릿 · 휴대폰)."""

from __future__ import annotations

import time
from typing import Any

from flask import Response, g, make_response, render_template, request

from foms.areas.construction_home.schemas.filters import parse_construction_dashboard_filters
from foms.areas.construction_home.schemas.page import PageAsk, PageShape, phone_mode
from foms.areas.construction_home.service.screen import build_screen
from foms.areas.construction_home.service.tablet_view import day_label, tablet_mode
from foms.core.auth import login_required
from foms.core.cache import format_slice_observations
from foms.core.db import get_db
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_permissions import can_act_construction, can_edit_erp
from foms.services.erp_policy import STAGE_LABELS
from foms.services.feature_flags import (
    is_first_visit_phone,
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_coarse_pointer_surfaces,
    wants_wide_only_surfaces,
    wants_wide_viewport_surfaces,
)
from foms.services.orders.team_labels import TEAM_LABELS


def _read_ask(user: Any) -> PageAsk:
    """주소에서 거르는 값 · 쪽 · 날짜 · 시공자를 읽는다."""
    args = request.args
    return PageAsk(
        user=user, filters=parse_construction_dashboard_filters(request, user), partner_org=partner_filter_value(request),
        page=args.get("page", 1, type=int), day=args.get("date"), worker=args.get("worker"),
    )


def _read_shape(ask: PageAsk) -> PageShape:
    """기기와 주소를 보고 어느 화면을 그릴지 정한다."""
    wanted = ask.filters
    mobile_v2 = is_mobile_v2_shell(resolve_shell_variant_cached(ask.user.id if ask.user else None))
    phone = phone_mode(phone=mobile_v2 and (not wants_wide_viewport_surfaces() or is_first_visit_phone(request)),
                       focus_order_id=wanted.focus_order_id, q=wanted.q, stage=wanted.stage, view=(request.args.get("view") or "").strip())
    # 태블릿을 세워 창이 좁아지면 휴대폰 화면을 그린다.
    tablet = "" if phone else tablet_mode(
        mobile_v2=mobile_v2, coarse=wants_coarse_pointer_surfaces(), wide=wants_wide_only_surfaces(),
        focus_order_id=wanted.focus_order_id, q=wanted.q, undated=request.args.get("undated") == "1")
    return PageShape(tablet=tablet, phone=phone, mobile_v2=mobile_v2)


def _render(ask: PageAsk, screen: dict[str, Any]) -> Response:
    """화면을 그린다. 틀 안에서 화면만 갈아 끼울 때는 조각만 보낸다."""
    user, wanted = ask.user, ask.filters
    template = "construction_home/fragment.html" if wants_erp_shell_tab_body(request) else "construction_home/page.html"
    started = time.perf_counter()
    response = make_response(render_template(
        template,
        **screen,
        filters={"stage": wanted.stage, "q": wanted.q, "sort": wanted.sort, "dir": wanted.sort_dir},
        team_labels=TEAM_LABELS,
        stage_labels=STAGE_LABELS,
        is_admin=user and user.role == "ADMIN",
        can_edit_erp=can_edit_erp(user),
        # 시공 단추는 저장할 때 서버가 보는 것과 같은 함수로 가린다. 눌러도 안 되는 단추를 보이지 않는다.
        can_act_construction=can_act_construction(user),
        erp_mine_only=ask.mine_only,
        today_iso=get_today_kst().isoformat(),
        cons_day_label=day_label,
    ))
    apply_ept_b7_render_headers(response, route_id="erp_construction_dashboard", render_ms=(time.perf_counter() - started) * 1000)
    return response


@login_required
def erp_construction_dashboard() -> Response:
    """시공 화면을 연다."""
    ask = _read_ask(getattr(g, "current_user", None))
    response = _render(ask, build_screen(get_db(), ask, _read_shape(ask)))
    # 그리는 시간만으로는 캐시가 비어 다시 센 시간이 보이지 않는다.
    slices = format_slice_observations()
    if slices:
        response.headers["X-FOMS-DASH-SLICES"] = slices
    apply_erp_shell_fragment_headers(response, request)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_construction_page.erp_construction_dashboard": erp_construction_dashboard,
}
