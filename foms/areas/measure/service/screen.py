"""실측 현황 화면 하나에 넣을 값을 모두 모은다."""

from __future__ import annotations

from typing import Any

from foms.areas.measure.queries.people import load_manager_color_slots
from foms.areas.measure.queries.scope import MEASUREMENT_MAIN_DISPLAY_CAP
from foms.areas.measure.schemas.look import Look
from foms.areas.measure.schemas.visit_marks import normalize_visit_date
from foms.areas.measure.service import board
from foms.areas.measure.service.delivery import attach_deliveries
from foms.areas.measure.service.glance import build_measurement_glance_groups
from foms.areas.measure.service.manager_colors import build_measurement_manager_color_map
from foms.areas.measure.service.managers import (
    _build_measurement_manager_options,
    _manager_name_for_sort,
    _sort_rows_by_manager,
    only_manager,
)
from foms.areas.measure.service.naver_strip import naver_dispatch_preview
from foms.areas.measure.service.phone_rows import build_phone_rows
from foms.areas.measure.service.tablet_cards import _build_tablet_card_view
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.auth.partner_scope import partner_mark_name
from foms.services.common.ept_b7_profile import phase
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.feature_flags import is_naver_bulk_dispatch_enabled
from foms.services.integrations.naver_commerce.constants import SOURCE_MARKER
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy


def build_screen(db, look: Look) -> dict[str, Any]:
    """화면 틀이 읽는 이름과 값."""
    freelancer = is_list_freelancer(look.user)
    cards = board.date_cards(db, look)
    rows, added_ids, total = board.list_rows(db, look)
    _mark_origin(rows)
    # 담당으로 먼저 거른 뒤에 품목 묶음을 찾는다. 담아 둔 이름에 주문 번호가 들어간다.
    rows = only_manager(rows, look.filters.manager_filter)
    if look.wide:
        board.attach_product_items(db, look, rows, added_ids)
    return {
        **_asked(look),
        "rows": rows,
        "main_rows_total": total,
        "main_rows_truncated": total > MEASUREMENT_MAIN_DISPLAY_CAP,
        "main_rows_display_cap": MEASUREMENT_MAIN_DISPLAY_CAP,
        "measurement_panel_dates": cards,
        **_managers(rows),
        **attach_deliveries(db, look, rows, hidden=freelancer),
        **_phone(db, look, rows),
        **_tablet(look, rows),
        **_allowed(look),
        "bulk_dispatch": _naver(db, look, hidden=bool(look.partner_org or freelancer)),
        "naver_bulk_dispatch_enabled": is_naver_bulk_dispatch_enabled(),
    }


def _asked(look: Look) -> dict[str, Any]:
    filters = look.filters
    return {
        "selected_date": filters.selected_date,
        "search_q": filters.search_q,
        "date_from": filters.date_from,
        "date_to": filters.date_to,
        "use_date_range": filters.use_range,
        "manager_filter": filters.manager_filter,
        "today_date": look.today_date,
        "erp_mine_only": look.mine,
    }


def _mark_origin(rows: list) -> None:
    """줄마다 어디서 온 주문인지(네이버 · 협력사) 적는다."""
    for order in rows:
        order.channel_source = 'NAVER' if (order.structured_data or {}).get('source') == SOURCE_MARKER else None
        order.partner_name = partner_mark_name(order)


def _managers(rows: list) -> dict[str, Any]:
    """줄을 담당 순서로 세우고 담당마다 색을 정한다."""
    options = _build_measurement_manager_options(load_erp_shipment_settings())
    _sort_rows_by_manager(rows, options)
    named = [{'manager_name': _manager_name_for_sort(order), 'order_id': order.id} for order in rows]
    return {
        "measurement_manager_options": options,
        "measurement_manager_color_map": build_measurement_manager_color_map(named, options),
    }


def _phone(db, look: Look, rows: list) -> dict[str, Any]:
    filters = look.filters
    # 기간을 볼 때의 날짜는 확인하지 않은 글자일 수 있어 '다녀옴'을 모두 끈다.
    visit_date = normalize_visit_date(filters.selected_date) if filters.use_single_day and not filters.use_range else None
    phone_rows = build_phone_rows(db, rows, look.user, visit_date) if look.phone else []
    color_slots = load_manager_color_slots(db) if phone_rows else {}
    return {
        "mobile_queue_rows": phone_rows,
        "mobile_glance_groups": build_measurement_glance_groups(phone_rows, color_slots),
        "measurement_visit_date": visit_date or '',
    }


def _tablet(look: Look, rows: list) -> dict[str, Any]:
    cards, buckets = _build_tablet_card_view(rows if look.wide else (), look.today)
    return {"tablet_card_view": cards, "tablet_bucket_counts": buckets}


def _allowed(look: Look) -> dict[str, Any]:
    return {
        "can_edit_erp": can_edit_erp(look.user),
        # '다녀옴' 단추는 저장하는 주소와 같은 규칙으로 켠다. can_edit_erp 와 다르다.
        "can_mark_measurement_visit": evaluate_policy(POLICY_REGISTRY['ERP_EDIT'], look.user).allowed,
    }


def _naver(db, look: Look, *, hidden: bool) -> dict | None:
    """그날 네이버로 받은 주문의 발송 띠. 손님 이름이 모두 실려 프리랜서와 협력사에는 주지 않는다."""
    with phase("naver_preview"):  # 주지 않을 때도 잰 시간은 남긴다. 답의 머리글에 늘 같은 이름이 실린다.
        return None if hidden else naver_dispatch_preview(db, look.filters.selected_date, look.today_date)
