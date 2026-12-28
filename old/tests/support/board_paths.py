"""현황판 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import re
from types import ModuleType
from typing import Any

from tests.support.area_paths import ROOT, AreaPaths

_TOWER = "foms.services.orders.dashboard_control_tower"
_COLORS = "foms.services.orders.calendar_amount_colors"
_LOAD = "foms.services.orders.calendar_company_load"
_WEATHER = "foms.services.orders.calendar_weather_timeline"
_READ = "foms.services.orders.dashboard_read_model"
_DTO = "foms.services.orders.dashboard_dto"
_FILTERS = "foms.services.orders.dashboard_filters"
_WEB = "foms.web.orders.dashboard"
_NEW = "foms.areas.board"

_CODE = {
    # 휴대폰 홈: 숫자판 · 달력 · 그날 목록 · 챙길 일
    "TOWER_PRICE_SD_SPEC": (f"{_TOWER}:TOWER_PRICE_SD_SPEC", f"{_NEW}.service.tower_amounts:TOWER_PRICE_SD_SPEC"),
    "RISK_KEYS": (f"{_TOWER}:RISK_KEYS", f"{_NEW}.schemas.risk:RISK_KEYS"),
    "_apply_mine_only": (f"{_TOWER}:_apply_mine_only", f"{_NEW}.service.tower_rules:_apply_mine_only"),
    "_as_visit_order_ids_for_date": (
        f"{_TOWER}:_as_visit_order_ids_for_date",
        f"{_NEW}.service.tower_rules:_as_visit_order_ids_for_date",
    ),
    "_construction_amount_parts": (
        f"{_TOWER}:_construction_amount_parts",
        f"{_NEW}.service.tower_amounts:_construction_amount_parts",
    ),
    "_construction_amounts": (f"{_TOWER}:_construction_amounts", f"{_NEW}.service.tower_amounts:_construction_amounts"),
    "_construction_dates_of": (f"{_TOWER}:_construction_dates_of", f"{_NEW}.queries.tower:_construction_dates_of"),
    "_construction_readiness": (f"{_TOWER}:_construction_readiness", f"{_NEW}.service.tower_rules:_construction_readiness"),
    "_day_counts": (f"{_TOWER}:_day_counts", f"{_NEW}.service.tower_rules:_day_counts"),
    "_field_ops_sort_key": (f"{_TOWER}:_field_ops_sort_key", f"{_NEW}.service.field_ops:_field_ops_sort_key"),
    "_field_sections": (f"{_TOWER}:_field_sections", f"{_NEW}.service.field_ops:_field_sections"),
    "_ids_balance_due": (f"{_TOWER}:_ids_balance_due", f"{_NEW}.service.risk:_ids_balance_due"),
    "_measure_readiness": (f"{_TOWER}:_measure_readiness", f"{_NEW}.service.tower_rules:_measure_readiness"),
    "_mine_open_count": (f"{_TOWER}:_mine_open_count", f"{_NEW}.service.tower_rules:_mine_open_count"),
    "_month_calendar": (f"{_TOWER}:_month_calendar", f"{_NEW}.service.tower_calendar:_month_calendar"),
    "_month_first": (f"{_TOWER}:_month_first", f"{_NEW}.schemas.months:_month_first"),
    "_record_construction_price": (
        f"{_TOWER}:_record_construction_price",
        f"{_NEW}.service.tower_amounts:_record_construction_price",
    ),
    "_risk_balance_due": (f"{_TOWER}:_risk_balance_due", f"{_NEW}.service.risk:_risk_balance_due"),
    "_risk_construction_unready": (f"{_TOWER}:_risk_construction_unready", f"{_NEW}.service.risk:_risk_construction_unready"),
    "_risk_drawing_stalled": (f"{_TOWER}:_risk_drawing_stalled", f"{_NEW}.service.risk:_risk_drawing_stalled"),
    "_risk_group": (f"{_TOWER}:_risk_group", f"{_NEW}.service.risk:_risk_group"),
    "_risk_measure_unassigned": (f"{_TOWER}:_risk_measure_unassigned", f"{_NEW}.service.risk:_risk_measure_unassigned"),
    "_thin_price_documents": (f"{_TOWER}:_thin_price_documents", f"{_NEW}.service.tower_amounts:_thin_price_documents"),
    "_time_group": (f"{_TOWER}:_time_group", f"{_NEW}.service.field_ops:_time_group"),
    "_tower_base_query": (f"{_TOWER}:_tower_base_query", f"{_NEW}.queries.tower:_tower_base_query"),
    "_type_counts_for_date": (f"{_TOWER}:_type_counts_for_date", f"{_NEW}.service.field_ops:_type_counts_for_date"),
    "build_field_ops_for_day": (f"{_TOWER}:build_field_ops_for_day", f"{_NEW}.service.field_ops:build_field_ops_for_day"),
    "build_mobile_control_tower": (f"{_TOWER}:build_mobile_control_tower", f"{_NEW}.service.tower:build_mobile_control_tower"),
    "build_month_calendar": (f"{_TOWER}:build_month_calendar", f"{_NEW}.service.tower_calendar:build_month_calendar"),
    "build_risk_frame": (f"{_TOWER}:build_risk_frame", f"{_NEW}.service.risk:build_risk_frame"),
    "build_risk_order_ids": (f"{_TOWER}:build_risk_order_ids", f"{_NEW}.service.risk:build_risk_order_ids"),
    "construction_amount_basis": (
        f"{_TOWER}:construction_amount_basis",
        f"{_NEW}.service.tower_amounts:construction_amount_basis",
    ),
    "construction_day_counts": (f"{_TOWER}:construction_day_counts", f"{_NEW}.service.tower_calendar:construction_day_counts"),
    "risk_row_cta_meta": (f"{_TOWER}:risk_row_cta_meta", f"{_NEW}.service.risk:risk_row_cta_meta"),
    "split_price_by_day": (f"{_TOWER}:split_price_by_day", f"{_NEW}.service.tower_amounts:split_price_by_day"),
    # 달력 금액 색
    "CALENDAR_COLORS_KEY": (f"{_COLORS}:CALENDAR_COLORS_KEY", f"{_NEW}.schemas.calendar_colors:CALENDAR_COLORS_KEY"),
    "CalendarColorsError": (f"{_COLORS}:CalendarColorsError", f"{_NEW}.schemas.calendar_colors:CalendarColorsError"),
    "DEFAULT_COLORS": (f"{_COLORS}:DEFAULT_COLORS", f"{_NEW}.schemas.calendar_colors:DEFAULT_COLORS"),
    "colors_version": (f"{_COLORS}:colors_version", f"{_NEW}.service.calendar_colors:colors_version"),
    "load_colors": (f"{_COLORS}:load_colors", f"{_NEW}.service.calendar_colors:load_colors"),
    "sanitize_colors": (f"{_COLORS}:sanitize_colors", f"{_NEW}.service.calendar_colors:sanitize_colors"),
    "tone_for": (f"{_COLORS}:tone_for", f"{_NEW}.service.calendar_colors:tone_for"),
    # 남은 시공 대수
    "company_load": (f"{_LOAD}:company_load", f"{_NEW}.service.company_load:company_load"),
    "company_separate_fingerprint": (
        f"{_LOAD}:company_separate_fingerprint",
        f"{_NEW}.service.company_load:company_separate_fingerprint",
    ),
    "remaining_units_by_day": (f"{_LOAD}:remaining_units_by_day", f"{_NEW}.queries.tower:remaining_units_by_day"),
    "shared_remaining_units_by_day": (
        f"{_LOAD}:shared_remaining_units_by_day",
        f"{_NEW}.service.company_load:shared_remaining_units_by_day",
    ),
    # 달력 날씨 띠
    "DEFAULT_LV": (f"{_WEATHER}:DEFAULT_LV", f"{_NEW}.service.weather_band:DEFAULT_LV"),
    "_sky_stops": (f"{_WEATHER}:_sky_stops", f"{_NEW}.service.weather_band:_sky_stops"),
    "runs": (f"{_WEATHER}:runs", f"{_NEW}.service.weather_band:runs"),
    "week_band_svg": (f"{_WEATHER}:week_band_svg", f"{_NEW}.service.weather_band:week_band_svg"),
    "timeline_defs": (f"{_WEATHER}:timeline_defs", f"{_NEW}.service.weather_band:timeline_defs"),
    "wx_timeline_band": (f"{_WEATHER}:wx_timeline_band", f"{_NEW}.service.weather_band:wx_timeline_band"),
    "week_slots": (f"{_WEATHER}:week_slots", f"{_NEW}.service.weather_band:week_slots"),
    # 주문 목록과 단계별 건수
    "_as_visit_order_id_query": (f"{_READ}:_as_visit_order_id_query", f"{_NEW}.queries.orders:_as_visit_order_id_query"),
    "_business_alert_date_values": (
        f"{_READ}:_business_alert_date_values",
        f"{_NEW}.service.summary:_business_alert_date_values",
    ),
    "build_orders_dashboard_queries": (
        f"{_READ}:build_orders_dashboard_queries",
        f"{_NEW}.service.orders:build_orders_dashboard_queries",
    ),
    "compute_orders_attachment_assignee_maps": (
        f"{_READ}:compute_orders_attachment_assignee_maps",
        f"{_NEW}.service.summary:compute_orders_attachment_assignee_maps",
    ),
    "compute_orders_summary_slice": (
        f"{_READ}:compute_orders_summary_slice",
        f"{_NEW}.service.summary:compute_orders_summary_slice",
    ),
    "compute_unassigned_intake_order_ids": (
        f"{_READ}:compute_unassigned_intake_order_ids",
        f"{_NEW}.service.summary:compute_unassigned_intake_order_ids",
    ),
    # 목록 줄 · 거르는 칸 · 화면
    "build_orders_row_dtos": (f"{_DTO}:build_orders_row_dtos", f"{_NEW}.service.rows:build_orders_row_dtos"),
    "OrdersDashboardFilters": (f"{_FILTERS}:OrdersDashboardFilters", f"{_NEW}.schemas.filters:OrdersDashboardFilters"),
    "parse_orders_dashboard_filters": (
        f"{_FILTERS}:parse_orders_dashboard_filters",
        f"{_NEW}.schemas.filters:parse_orders_dashboard_filters",
    ),
    "_channel_desk_url": (f"{_WEB}:_channel_desk_url", f"{_NEW}.routes.page:_channel_desk_url"),
    # 확정 전 희망일 줄. 다른 구역의 함수라 새 코드에서는 만든 모듈에서 바로 가져온다.
    "pending_request_rows": (f"{_TOWER}:pending_request_rows", "foms.services.partners.schedule_request:pending_request_rows"),
    # 글자를 살피는 시험이 통째로 읽는 모듈
    "ORDERS_QUERY_MODULE": (_READ, f"{_NEW}.queries.orders"),
}

_PATCHES = {
    # 태블릿 옆 창이 목록과 함께 쓰는 함수
    "sheet_row_values": (f"{_WEB}:build_orders_row_dtos", f"{_NEW}.routes.sheet:build_orders_row_dtos"),
    "sheet_photos": (
        f"{_WEB}:batch_resolve_queue_attachment_preview_items",
        f"{_NEW}.routes.sheet:batch_resolve_queue_attachment_preview_items",
    ),
    "_apply_mine_only": (f"{_TOWER}:_apply_mine_only", f"{_NEW}.service.tower:_apply_mine_only"),
    "TOWER_PRICE_SD_SPEC": (f"{_TOWER}:TOWER_PRICE_SD_SPEC", f"{_NEW}.service.tower_amounts:TOWER_PRICE_SD_SPEC"),
    "erp_shipping_price_from_structured": (
        f"{_TOWER}:erp_shipping_price_from_structured",
        f"{_NEW}.service.tower_amounts:erp_shipping_price_from_structured",
    ),
    "now_kst": (f"{_WEATHER}:now_kst", f"{_NEW}.service.weather_band:now_kst"),
    "remaining_units_by_day": (f"{_LOAD}:remaining_units_by_day", f"{_NEW}.service.company_load:remaining_units_by_day"),
    "erp_row_is_on_hold": (f"{_DTO}:erp_row_is_on_hold", f"{_NEW}.service.rows:erp_row_is_on_hold"),
    "build_dashboard_cache_key": (f"{_WEB}:build_dashboard_cache_key", f"{_NEW}.service.page:build_dashboard_cache_key"),
    "get_or_compute_dashboard_slice": (
        f"{_WEB}:get_or_compute_dashboard_slice",
        f"{_NEW}.service.page:get_or_compute_dashboard_slice",
    ),
    "build_mobile_control_tower": (f"{_WEB}:build_mobile_control_tower", f"{_NEW}.service.page:build_mobile_control_tower"),
    "build_split_master_cards": (f"{_WEB}:build_split_master_cards", f"{_NEW}.routes.page:build_split_master_cards"),
    "build_split_side_items": (f"{_WEB}:build_split_side_items", f"{_NEW}.routes.page:build_split_side_items"),
    "company_separate_fingerprint": (
        f"{_WEB}:company_separate_fingerprint",
        f"{_NEW}.routes.phone_home:company_separate_fingerprint",
    ),
    "get_today_kst": (f"{_READ}:get_today_kst", f"{_NEW}.service.orders:get_today_kst"),
    # 단계별 건수를 세는 쪽의 오늘. 옛 코드에서는 get_today_kst 와 같은 자리다.
    "get_today_kst_in_summary": (f"{_READ}:get_today_kst", f"{_NEW}.service.summary:get_today_kst"),
    # 그날 목록이 읽는 출고가. 옛 코드에서는 erp_shipping_price_from_structured 와 같은 자리다.
    "erp_shipping_price_in_day_list": (
        f"{_TOWER}:erp_shipping_price_from_structured",
        f"{_NEW}.service.field_ops:erp_shipping_price_from_structured",
    ),
}

# 템플릿은 templates 아래, 스크립트와 CSS 는 static 아래 경로로 적는다. 새 이름이 정해지면 뒤 칸을 채운다.
_FILES = {
    # PC 와 태블릿 화면
    "PAGE_TEMPLATE": ("orders/dashboard.html", "board/page.html"),
    "FRAGMENT_TEMPLATE": ("orders/partials/dashboard_main.html", "board/body.html"),
    "GRID_TEMPLATE": ("orders/partials/dashboard_grid.html", "board/grid.html"),
    "FILTERS_TEMPLATE": ("orders/partials/dashboard_filters.html", "board/filters.html"),
    "MODALS_TEMPLATE": ("orders/partials/dashboard_modals.html", "board/modals.html"),
    # 수정 요청 창의 보내기 단추에 달린 표시. 새 단추가 함수를 부르는지는 tests/frontend/board/desk/windows.test.ts 가 본다.
    "SEND_REVISION_MARK": ('onclick="submitDrawingRevision()"', "data-board-send-revision"),
    "STYLES_TEMPLATE": ("orders/partials/dashboard_styles.html", "board/styles.html"),
    "TABLET_SHEET_TEMPLATE": ("orders/partials/tablet_dashboard_sheet.html", "board/sheet.html"),
    "TABLET_TOPBAR_TEMPLATE": ("orders/partials/tablet_dashboard_topbar.html", "board/tablet_topbar.html"),
    "TABLET_AI_PROPOSAL_TEMPLATE": ("orders/partials/tablet_sheet_ai_proposal.html", "board/sheet_ai_proposal.html"),
    "TABLET_GRID_TEMPLATE": ("orders/partials/tablet_workqueue_grid.html", "board/tablet_grid.html"),
    "NOTIFICATIONS_CSS": ("css/contexts/orders/dashboard-gateway-notifications.css", "../frontend/board/css/notifications.css"),
    "NOTIFICATIONS_SCRIPT": ("js/orders/dashboard-notifications.js", "js/orders/dashboard-notifications.js"),
    "GRID_CSS": ("css/contexts/orders/dashboard-grid.css", "dist/board.css"),
    # PC 주문 표에서 고객 칸부터 열기 단추까지. 새 화면은 파일을 따로 둔다.
    "GRID_CELLS": ("orders/partials/dashboard_grid.html", "board/grid_cells.html"),
    # 회사마다 다른 이름은 새 화면에서 값으로 받는다.
    "FACTORY2_TEXT": ("라홈시스템", "{{ company.factory2_label }}"),
    "GRID_CSS_LOADER": ("orders/partials/dashboard_styles.html", "board/body.html"),
    "GRID_CSS_LINK": ("css/contexts/orders/dashboard-grid.css", "dist/board.css"),
    "PAGE_CSS_LINK": ("css/components/foms-draft-resume.css", "dist/board.css"),
    "HERO_CSS_LINK": ("css/components/foms-v2-cs-hero.css", "dist/board.css"),
    "CALL_LOG_CSS_LINK": ("css/components/foms-call-log.css", "dist/board.css"),
    "DRAFT_CSS": ("css/components/foms-draft-resume.css", "../frontend/board/css/draft.css"),
    "PHONE_WEATHER_LINK": ("css/contexts/orders/dashboard-tower-weather.css", "dist/board-phone.css"),
    # 휴대폰 화면
    "DRAFT_BAR_TEMPLATE": ("orders/partials/draft_resume_bar.html", "board/phone/draft_bar.html"),
    "PHONE_BODY_TEMPLATE": ("orders/partials/dashboard_mobile_v2_body.html", "board/phone/body.html"),
    "PHONE_CHUNK_TEMPLATE": ("orders/partials/dashboard_mobile_v2_chunk.html", "board/phone/queue_chunk.html"),
    "PHONE_QUEUE_TEMPLATE": ("orders/partials/dashboard_mobile_queue_sections.html", "board/phone/queue.html"),
    "PHONE_FILTER_TEMPLATE": ("orders/partials/dashboard_mobile_filter_sheet.html", "board/phone/filter_sheet.html"),
    "PHONE_HOME_TEMPLATE": ("orders/partials/dashboard_mobile_tower.html", "board/phone/tower.html"),
    "PHONE_CALENDAR_TEMPLATE": ("orders/partials/dashboard_mobile_tower_calendar.html", "board/phone/calendar.html"),
    "PHONE_DAY_LIST_TEMPLATE": ("orders/partials/dashboard_mobile_tower_field_list.html", "board/phone/day_list.html"),
    "PHONE_HOME_CSS_LINK": ("css/contexts/orders/dashboard-control-tower.css", "dist/board-phone.css"),
    "PHONE_HOME_CSS": ("css/contexts/orders/dashboard-control-tower.css", "../frontend/board/phone-css/home.css"),
    "PHONE_WEATHER_CSS": ("css/contexts/orders/dashboard-tower-weather.css", "../frontend/board/phone-css/weather.css"),
    "PHONE_SHELL_SCRIPTS": (
        ("js/foms/mobile-queue-scroll.js", "js/foms/mobile-queue-focus.js", "js/foms/mobile-tower.js", "js/foms/mobile-tower-colors.js"),
        ("dist/board-phone.js",),
    ),
    "PHONE_HOME_SCRIPT": ("js/foms/mobile-tower.js", "../frontend/board/phone/tower.ts"),
    "PHONE_COLORS_SCRIPT": ("js/foms/mobile-tower-colors.js", "../frontend/board/phone/colors.ts"),
    "QUEUE_SCROLL_SCRIPT": ("js/foms/mobile-queue-scroll.js", "../frontend/board/queue/more-cards.ts"),
    "QUEUE_FOCUS_SCRIPT": ("js/foms/mobile-queue-focus.js", "../frontend/board/queue/focus-card.ts"),
    # 글자를 살피는 시험이 읽는 서버 파일. 저장소 맨 위에서 본 경로다.
    "PAGE_ROUTE_SOURCE": ("foms/web/orders/dashboard.py", "foms/areas/board/routes/page.py"),
    "SHEET_ROUTE_SOURCE": ("foms/web/orders/dashboard.py", "foms/areas/board/routes/sheet.py"),
    "QUERIES_SOURCE": ("foms/services/orders/dashboard_read_model.py", "foms/areas/board/queries/orders.py"),
    "MINE_RULES_SOURCE": ("foms/services/orders/dashboard_control_tower.py", "foms/areas/board/service/tower_rules.py"),
}

_INCLUDED = re.compile(r"\{% include '(board/[^']+)' %\}")
_TABLE = AreaPaths("board", _CODE, _PATCHES, _FILES)


def template_text(name: str) -> str:
    """표에 적힌 템플릿의 글. 현황판이 따로 떼어 둔 조각은 부르는 자리에 펼쳐서 준다."""
    return _INCLUDED.sub(lambda found: template_text(found[1]), (ROOT / "templates" / name).read_text(encoding="utf-8"))


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
