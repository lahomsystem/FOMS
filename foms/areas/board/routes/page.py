"""현황판 화면의 주소."""

from __future__ import annotations

import datetime
import time
from typing import Any, NamedTuple

from flask import (
    Response,
    flash,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)

from foms.areas.board.routes.history_link import _history_more_link
from foms.areas.board.queries.page import Db
from foms.areas.board.routes.calendar_colors import _can_edit_calendar_colors
from foms.areas.board.schemas.filters import (
    OrdersDashboardFilters,
    parse_orders_dashboard_filters,
)
from foms.areas.board.service.page import (
    Found,
    Viewer,
    add_photos,
    chosen_filters,
    find_orders,
    page_orders,
    page_rows,
    phone_home,
    stage_counts,
)
from foms.areas.board.service.risk import build_risk_frame, risk_row_cta_meta
from foms.areas.board.service.weather_band import timeline_defs, wx_timeline_band
from foms.core.auth import current_user, login_required
from foms.core.company import current_company
from foms.core.db import get_db
from foms.core.settings import env_text
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    shell_marker_args,
    wants_erp_shell_tab_body,
)
from foms.services.common.partner_order_filter import partner_filter_args
from foms.services.erp_permissions import can_edit_construction_schedule, can_edit_erp
from foms.services.erp_policy import STAGE_LABELS
from foms.services.feature_flags import (
    env_bool_or_mobile_v2,
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_mobile_width_surfaces,
    wants_wide_viewport_surfaces,
    wizard_new_order_enabled,
)
from foms.services.foms_split_view import (
    build_split_master_cards,
    build_split_side_items,
)
from foms.services.order_draft_service import count_open_drafts
from foms.services.orders.status_constants import BULK_ACTION_STATUS
from foms.services.orders.team_labels import TEAM_LABELS
from foms.services.production.defect_board_read import mark_open_defects
from foms.services.shipment.search_list import cancelled_on_board

#: 여러 주문을 한꺼번에 바꿀 때 고르지 못하는 상태. 완료와 AS 는 제 단추로만 바꾸며, 여기서 골라도 서버가 막는다.
NOT_IN_BULK = ("COMPLETED", "AS", "AS_RECEIVED", "AS_COMPLETED")
#: 접수한 지 이 날수가 지난 주문은 CS 화면에서 기한이 지났다고 알린다.
CS_DUE_DAYS = 2


class Screen(NamedTuple):
    """이 요청에 그릴 화면.

    Attributes:
        is_phone_shell: 휴대폰 화면을 쓰는 사람인지. 그 사람이 PC 로 열어도 참이다.
        draws_phone: 휴대폰 폭에서 보이는 부분을 그리는지.
        is_split: 태블릿 나눠 보기를 그리는지.
        is_more: 휴대폰 목록에 이어 붙일 다음 쪽만 달라는 요청인지.
        is_home: 휴대폰 홈인지. 아니면 휴대폰에는 주문 목록이 나온다.
    """

    is_phone_shell: bool
    draws_phone: bool
    is_split: bool
    is_more: bool
    is_home: bool


@login_required
def erp_dashboard() -> Any:
    """진행 중인 주문 목록과 단계별 건수, 휴대폰 홈을 보여 준다."""
    db = get_db()
    viewer = _viewer()
    filters = parse_orders_dashboard_filters(request)
    found = find_orders(db, viewer, filters, max(request.args.get("page", 1, type=int), 1))
    searches_all = _searches_all_orders(viewer, filters, found.page)
    if searches_all and _should_try_history(found):
        return _to_history(filters.q)

    history_more = _history_more_link(db, filters.q) if searches_all and not filters.risk else None
    cancelled = _cancelled_matches(db, viewer, filters, found.page)
    shown = page_orders(db, viewer, filters, found)
    counts = stage_counts(viewer, filters, found)
    rows = page_rows(db, viewer, filters, found.page, shown)
    if filters.risk:
        _add_risk_buttons(rows, filters.risk)
    add_photos(db, rows)

    started = time.perf_counter()
    screen = _screen(viewer, filters)
    home = phone_home(db, viewer, found.today_iso, filters.tower_mine) if screen.is_home and screen.draws_phone else None
    if screen.is_phone_shell and screen.draws_phone and not screen.is_home:
        mark_open_defects(db, rows, found.today)
    listed = _list_values(viewer, filters, found, counts, rows)
    if screen.is_more:
        return _next_page(viewer, listed)
    body = render_template(
        "board/body.html" if wants_erp_shell_tab_body(request) else "board/page.html",
        **listed,
        **_home_values(db, viewer, filters, screen, home),
        **_page_values(viewer, filters, found),
        **_split_values(viewer, screen, rows),
        history_more=history_more,
        cancelled=cancelled,
    )
    response = make_response(body)
    apply_erp_shell_fragment_headers(response, request)
    apply_ept_b7_render_headers(response, route_id="erp_dashboard", render_ms=(time.perf_counter() - started) * 1000.0)
    return response


def _viewer() -> Viewer:
    user = current_user()
    is_admin = user.role == "ADMIN"
    return Viewer(
        user=user, is_admin=is_admin, can_edit=can_edit_erp(user), is_freelancer=is_list_freelancer(user),
        fingerprint=_orders_user_visibility_fingerprint(user, is_admin),
    )


def _orders_user_visibility_fingerprint(current_user, is_admin: bool) -> dict:
    """담아 둔 값을 사람마다 나누는 열쇠 조각. 건수 · 내 것 · 팀에 따라 보이는 것이 여기서 갈린다.

    프리랜서는 '내 것'을 이어진 주문으로 따지므로 표시를 하나 더 넣는다. 프리랜서로 정하거나 푼 뒤에
    앞서 담아 둔 값을 받지 않는다.
    """
    if not current_user:
        return {"user_id": None, "role": None, "username": None, "name": None, "is_admin": bool(is_admin)}
    fingerprint = {
        "user_id": getattr(current_user, "id", None),
        "role": getattr(current_user, "role", None),
        "username": getattr(current_user, "username", None),
        "name": getattr(current_user, "name", None),
        "is_admin": bool(is_admin),
    }
    if is_list_freelancer(current_user):
        fingerprint["freelancer"] = True
    return fingerprint


def _is_narrowed(filters: OrdersDashboardFilters) -> bool:
    """내 것 · 팀 · 급한 주문 · 알림 · 보류처럼 현황판에만 있는 조건을 걸었는지. 과거 이력에는 이 조건이 없다."""
    return any((
        request.args.get("mine") == "1", filters.team, filters.urgent == "1", filters.has_alert == "1", filters.alert_type,
        filters.hold,
    ))


def _searches_all_orders(viewer: Viewer, filters: OrdersDashboardFilters, page: int) -> bool:
    """현황판 밖의 지난 주문까지 찾아 줄 검색인지. 프리랜서는 남의 주문이 나올 수 있어 뺀다."""
    return bool(
        filters.q and page == 1 and not filters.focus_order_id and not _is_narrowed(filters) and not viewer.is_freelancer
    )


def _cancelled_matches(db: Any, viewer: Viewer, filters: OrdersDashboardFilters, page: int) -> list[dict[str, Any]]:
    """찾는 말에 맞는 휴지통 주문의 '취소' 줄. 첫 쪽에만 보이고, 팀 · 긴급 · 알림 · 보류 · 챙길 일로 좁혔으면 안 보인다."""
    narrowed = (filters.team or filters.urgent == "1" or filters.has_alert == "1" or filters.alert_type or filters.hold
                or filters.risk)
    if not filters.q or page > 1 or filters.focus_order_id or narrowed or viewer.is_freelancer:
        return []
    return cancelled_on_board(db, viewer.user, filters.q, partner_org=filters.partner_org, mine_only=bool(filters.mine))


def _should_try_history(found: Found) -> bool:
    """찾은 것이 없어 과거 이력으로 보낼지. 이력에서 온 사람은 다시 보내지 않는다."""
    return found.total == 0 and request.args.get("from_history") != "1" and request.args.get("from_dashboard") != "1"


def _to_history(words: str) -> Any:
    flash("ERP 대시보드에서 결과가 없어 과거 이력 검색으로 이동했습니다.", "info")
    return redirect(url_for(
        "erp_history.history_dashboard",
        **{"q": words, "from_dashboard": "1", **partner_filter_args(request), **shell_marker_args(request)},
    ))


def _channel_desk_url() -> str:
    """채널톡 상담 화면의 주소. 휴대폰에 앱이 있으면 앱이 열린다."""
    return env_text("CHANNEL_DESK_URL", "https://desk.channel.io/haud")


def _add_risk_buttons(rows: list[dict[str, Any]], risk: str) -> None:
    """챙길 일 목록의 줄마다 지금 할 일 단추를 하나씩 넣는다."""
    button = risk_row_cta_meta(risk)
    for row in rows:
        row["risk_cta"] = {
            "label": button["label"], "icon": button["icon"], "tone": button["tone"],
            "href": _risk_button_link(button["kind"], row), "external": button["kind"] == "channel",
        }


def _risk_button_link(kind: str, row: dict[str, Any]) -> str:
    """단추를 누르면 갈 곳. 전화 단추인데 번호가 없으면 주문 상세로 보낸다."""
    if kind == "channel":
        return _channel_desk_url()
    if kind == "edit":
        return url_for("order_edit.edit_order", order_id=row["id"], open="erp-order", focus="assignee")
    digits = "".join(letter for letter in str(row["phone"]) if letter.isdigit())
    return f"tel:{digits}" if digits else url_for("erp_dashboard.erp_order_mobile_detail", order_id=row["id"])


def _screen(viewer: Viewer, filters: OrdersDashboardFilters) -> Screen:
    is_phone_shell = is_mobile_v2_shell(resolve_shell_variant_cached(viewer.user.id))
    is_more = is_phone_shell and request.args.get("mobile_chunk") == "1"
    return Screen(
        is_phone_shell=is_phone_shell,
        draws_phone=wants_mobile_width_surfaces(),
        is_split=(
            is_phone_shell and env_bool_or_mobile_v2("FOMS_TABLET_SPLIT_VIEW_ENABLED", mobile_v2_active=True)
            and wants_wide_viewport_surfaces()
        ),
        is_more=is_more,
        is_home=is_phone_shell and not is_more and not _asks_for_list(filters),
    )


def _asks_for_list(filters: OrdersDashboardFilters) -> bool:
    """찾거나 거르거나 목록을 달라고 했는지. 휴대폰은 이때 홈 대신 주문 목록을 보여 준다."""
    return _is_narrowed(filters) or any((
        filters.q, filters.effective_stage, filters.today == "1", filters.date, filters.risk, filters.partner_org,
        request.args.get("view") == "queue", request.args.get("focus_order"),
    ))


def _list_values(
    viewer: Viewer, filters: OrdersDashboardFilters, found: Found, counts: dict[str, Any], rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """목록을 그리는 값. 온 화면과 이어 붙일 다음 쪽이 함께 쓴다."""
    return {
        "orders": rows,
        "filters": {
            "stage": filters.effective_stage,
            **chosen_filters(filters),
            "sort": filters.sort,
            "dir": filters.sort_dir,
            "today": filters.today,
            "date": filters.date,
            "field": filters.field,
            "risk": filters.risk,
            "hold": filters.hold,
        },
        "kpis": counts["kpis"],
        "process_steps": counts["process_steps"],
        "page": found.page,
        "total_pages": found.pages,
        "total_orders": found.total,
        "can_edit_erp": viewer.can_edit,
    }


def _next_page(viewer: Viewer, listed: dict[str, Any]) -> Response:
    """휴대폰 목록 끝에 이어 붙일 다음 쪽."""
    response = make_response(render_template(
        "board/phone/queue_chunk.html", **listed, current_user=viewer.user,
    ))
    apply_erp_shell_fragment_headers(response, request)
    return response


def _home_values(
    db: Db, viewer: Viewer, filters: OrdersDashboardFilters, screen: Screen, home: dict[str, Any] | None,
) -> dict[str, Any]:
    """휴대폰 홈과 그 머리에 그릴 값."""
    has_drafts = screen.is_phone_shell and screen.draws_phone and wizard_new_order_enabled(viewer.user.id)
    # 쓰다 만 주문 수는 처음 그릴 때 넣는다. 나중에 띠가 끼어들면 아래 단추가 밀려 잘못 누른다.
    drafts = count_open_drafts(db, viewer.user.id) if has_drafts else 0
    other_side = {} if filters.tower_mine else {"tower_mine": "1"}
    return {
        "tower_mode": screen.is_home,
        "control_tower": home,
        "draft_resume_count": drafts,
        "tower_mine_active": filters.tower_mine,
        "calendar_colors_editable": _can_edit_calendar_colors(viewer.user),
        "wx_timeline_band": wx_timeline_band,
        "wx_timeline_defs": timeline_defs,
        "mobile_shell_show_mytasks": screen.is_home,
        "mobile_shell_mytasks_active": filters.tower_mine,
        "mobile_shell_mytasks_href": url_for("erp_dashboard.erp_dashboard", **other_side),
    }


def _page_values(viewer: Viewer, filters: OrdersDashboardFilters, found: Found) -> dict[str, Any]:
    """온 화면의 머리와 고르는 칸에 그릴 값."""
    back = url_for("erp_dashboard.erp_dashboard")
    return {
        "erp_dashboard_fragment": wants_erp_shell_tab_body(request),
        "risk_frame": build_risk_frame(filters.risk, found.total, back_href=back) if filters.risk else None,
        "cs_overdue_before": (found.today - datetime.timedelta(days=CS_DUE_DAYS)).isoformat(),
        "today_iso": found.today_iso,
        "team_labels": TEAM_LABELS,
        "stage_labels": STAGE_LABELS,
        "is_admin": viewer.is_admin,
        "company": current_company(),
        "status_choices": [
            *((code, label) for code, label in BULK_ACTION_STATUS.items() if code not in NOT_IN_BULK),
            ("DELETED", "삭제(휴지통)"),
        ],
    }


def _split_values(viewer: Viewer, screen: Screen, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """태블릿 나눠 보기의 주문 카드와 옆 차림표."""
    if not screen.is_split:
        return {"foms_split_enabled": False, "master_cards": [], "side_items": []}
    return {
        "foms_split_enabled": True,
        "master_cards": build_split_master_cards(
            rows, active_order_id=request.args.get("order", type=int) or None,
            can_open=can_edit_construction_schedule(viewer.user),
        ),
        "side_items": build_split_side_items(viewer.user),
    }


@login_required
def erp_dashboard_trailing_slash():
    """끝에 빗금이 붙은 채 저장해 둔 주소를 제 주소로 보낸다."""
    return redirect(url_for('erp_dashboard.erp_dashboard', **request.args))


NEW_VIEWS = {
    "erp_dashboard.erp_dashboard": erp_dashboard,
    "erp_dashboard.erp_dashboard_trailing_slash": erp_dashboard_trailing_slash,
}
