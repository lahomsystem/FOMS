"""시공비 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE = {
    # settings_api
    "settings_api": ("foms.api.installer_pay.settings_api", "foms.areas.crew_pay.routes.settings"),
    # adjust
    "amount_keys": ("foms.services.installer_pay.adjust:amount_keys", "foms.areas.crew_pay.service.adjust:amount_keys"),
    "month_adjustments": (
        "foms.services.installer_pay.adjust:month_adjustments",
        "foms.areas.crew_pay.service.adjust:month_adjustments",
    ),
    "months_around": (
        "foms.services.installer_pay.adjust:months_around",
        "foms.areas.crew_pay.schemas.month_names:months_around",
    ),
    "shift_month": (
        "foms.services.installer_pay.adjust:shift_month",
        "foms.areas.crew_pay.schemas.month_names:shift_month",
    ),
    # as_cases
    "as_case_dict": (
        "foms.services.installer_pay.as_cases:as_case_dict",
        "foms.areas.crew_pay.service.as_cases:as_case_dict",
    ),
    "as_cases_from_structured": (
        "foms.services.installer_pay.as_cases:as_cases_from_structured",
        "foms.areas.crew_pay.service.as_cases:as_cases_from_structured",
    ),
    "case_for": ("foms.services.installer_pay.as_cases:case_for", "foms.areas.crew_pay.service.as_cases:case_for"),
    "no_visit_day": (
        "foms.services.installer_pay.as_cases:no_visit_day",
        "foms.areas.crew_pay.service.as_cases:no_visit_day",
    ),
    # as_duty
    "as_duty_keys": (
        "foms.services.installer_pay.as_duty:as_duty_keys",
        "foms.areas.crew_pay.service.as_duty:as_duty_keys",
    ),
    # classify
    "find_category": (
        "foms.services.installer_pay.classify:find_category",
        "foms.areas.crew_pay.service.classify:find_category",
    ),
    "height_category": (
        "foms.services.installer_pay.classify:height_category",
        "foms.areas.crew_pay.service.classify:height_category",
    ),
    "match_key": ("foms.services.installer_pay.classify:match_key", "foms.areas.crew_pay.service.classify:match_key"),
    # closing
    "closing": ("foms.services.installer_pay.closing", "foms.areas.crew_pay.service.closing"),
    # days
    "DEFAULT_MIN_DAY_UNITS": (
        "foms.services.installer_pay.days:DEFAULT_MIN_DAY_UNITS",
        "foms.areas.crew_pay.service.days:DEFAULT_MIN_DAY_UNITS",
    ),
    "DayOverride": ("foms.services.installer_pay.days:DayOverride", "foms.areas.crew_pay.service.days:DayOverride"),
    "Extra": ("foms.services.installer_pay.days:Extra", "foms.areas.crew_pay.service.days:Extra"),
    "KIND_FILL": ("foms.services.installer_pay.days:KIND_FILL", "foms.areas.crew_pay.service.days:KIND_FILL"),
    "KIND_FREIGHT": ("foms.services.installer_pay.days:KIND_FREIGHT", "foms.areas.crew_pay.service.days:KIND_FREIGHT"),
    "REASON_FILL_HELD": (
        "foms.services.installer_pay.days:REASON_FILL_HELD",
        "foms.areas.crew_pay.service.days:REASON_FILL_HELD",
    ),
    "REASON_FREIGHT_HELD": (
        "foms.services.installer_pay.days:REASON_FREIGHT_HELD",
        "foms.areas.crew_pay.service.days:REASON_FREIGHT_HELD",
    ),
    "REASON_NO_DISTANCE": (
        "foms.services.installer_pay.days:REASON_NO_DISTANCE",
        "foms.areas.crew_pay.service.days:REASON_NO_DISTANCE",
    ),
    "REASON_NO_REGION": (
        "foms.services.installer_pay.days:REASON_NO_REGION",
        "foms.areas.crew_pay.service.freight_region:REASON_NO_REGION",
    ),
    "REASON_NO_TAX_TYPE": (
        "foms.services.installer_pay.days:REASON_NO_TAX_TYPE",
        "foms.areas.crew_pay.service.person_totals:REASON_NO_TAX_TYPE",
    ),
    "TAX_NONE": ("foms.services.installer_pay.days:TAX_NONE", "foms.areas.crew_pay.service.person_totals:TAX_NONE"),
    "TAX_VAT_10": ("foms.services.installer_pay.days:TAX_VAT_10", "foms.areas.crew_pay.service.person_totals:TAX_VAT_10"),
    "TAX_WITHHOLD_3_3": (
        "foms.services.installer_pay.days:TAX_WITHHOLD_3_3",
        "foms.areas.crew_pay.service.person_totals:TAX_WITHHOLD_3_3",
    ),
    "compute_days": ("foms.services.installer_pay.days:compute_days", "foms.areas.crew_pay.service.days:compute_days"),
    "day_min_units": (
        "foms.services.installer_pay.days:day_min_units",
        "foms.areas.crew_pay.service.days:day_min_units",
    ),
    "person_totals": (
        "foms.services.installer_pay.days:person_totals",
        "foms.areas.crew_pay.service.person_totals:person_totals",
    ),
    "tax_breakdown": (
        "foms.services.installer_pay.days:tax_breakdown",
        "foms.areas.crew_pay.service.person_totals:tax_breakdown",
    ),
    "usable_distance_m": (
        "foms.services.installer_pay.days:usable_distance_m",
        "foms.areas.crew_pay.service.days:usable_distance_m",
    ),
    # distance
    "distance": ("foms.services.installer_pay.distance", "foms.areas.crew_pay.service.distance"),
    "origin_from_settings": (
        "foms.services.installer_pay.distance:origin_from_settings",
        "foms.areas.crew_pay.service.distance:origin_from_settings",
    ),
    # entries
    "entries": ("foms.services.installer_pay.entries", "foms.areas.crew_pay.service.entries"),
    # entry_inputs
    "entries_to_inputs": (
        "foms.services.installer_pay.entry_inputs:entries_to_inputs",
        "foms.areas.crew_pay.service.entry_inputs:entries_to_inputs",
    ),
    # workbook_writer
    "Cell": (
        "foms.services.installer_pay.workbook_writer:Cell",
        "foms.areas.crew_pay.service.workbook_writer:Cell",
    ),
    "Sheet": (
        "foms.services.installer_pay.workbook_writer:Sheet",
        "foms.areas.crew_pay.service.workbook_writer:Sheet",
    ),
    "build_workbook": (
        "foms.services.installer_pay.workbook_writer:build_workbook",
        "foms.areas.crew_pay.service.workbook_writer:build_workbook",
    ),
    "clean_sheet_names": (
        "foms.services.installer_pay.workbook_writer:clean_sheet_names",
        "foms.areas.crew_pay.service.workbook_writer:clean_sheet_names",
    ),
    # export
    "_day_rows": ("foms.services.installer_pay.export:_day_rows", "foms.areas.crew_pay.service.export:_day_rows"),
    "_line_note": ("foms.services.installer_pay.export:_line_note", "foms.areas.crew_pay.service.export:_line_note"),
    "build_export": (
        "foms.services.installer_pay.export:build_export",
        "foms.areas.crew_pay.service.export:build_export",
    ),
    "export_file_names": (
        "foms.services.installer_pay.export:export_file_names",
        "foms.areas.crew_pay.service.export:export_file_names",
    ),
    # freight
    "freight_for_km": (
        "foms.services.installer_pay.freight:freight_for_km",
        "foms.areas.crew_pay.service.freight:freight_for_km",
    ),
    "freight_for_meters": (
        "foms.services.installer_pay.freight:freight_for_meters",
        "foms.areas.crew_pay.service.freight:freight_for_meters",
    ),
    "km_from_meters": (
        "foms.services.installer_pay.freight:km_from_meters",
        "foms.areas.crew_pay.service.freight:km_from_meters",
    ),
    # home_card
    "home_card": ("foms.services.installer_pay.home_card", "foms.areas.crew_pay.service.home_card"),
    "home_pay_card": (
        "foms.services.installer_pay.home_card:home_pay_card",
        "foms.areas.crew_pay.service.home_card:home_pay_card",
    ),
    # inquiries
    "answer_inquiry": (
        "foms.services.installer_pay.inquiries:answer_inquiry",
        "foms.areas.crew_pay.service.inquiries:answer_inquiry",
    ),
    "create_inquiry": (
        "foms.services.installer_pay.inquiries:create_inquiry",
        "foms.areas.crew_pay.service.inquiries:create_inquiry",
    ),
    # issues
    "CORE_CODES": ("foms.services.installer_pay.issues:CORE_CODES", "foms.areas.crew_pay.service.issues:CORE_CODES"),
    "ISSUE_KINDS": ("foms.services.installer_pay.issues:ISSUE_KINDS", "foms.areas.crew_pay.service.issues:ISSUE_KINDS"),
    "code_for_reason": (
        "foms.services.installer_pay.issues:code_for_reason",
        "foms.areas.crew_pay.service.issues:code_for_reason",
    ),
    "collect_issues": (
        "foms.services.installer_pay.issues:collect_issues",
        "foms.areas.crew_pay.service.issues:collect_issues",
    ),
    # item_picks
    "CategoryPick": (
        "foms.services.installer_pay.item_picks:CategoryPick",
        "foms.areas.crew_pay.service.item_picks:CategoryPick",
    ),
    "WorkerPick": (
        "foms.services.installer_pay.item_picks:WorkerPick",
        "foms.areas.crew_pay.service.item_picks:WorkerPick",
    ),
    # line_tick_view
    "ADMIN_COLOR": (
        "foms.services.installer_pay.line_tick_view:ADMIN_COLOR",
        "foms.areas.crew_pay.service.line_tick_view:ADMIN_COLOR",
    ),
    "PALETTE_SIZE": (
        "foms.services.installer_pay.line_tick_view:PALETTE_SIZE",
        "foms.areas.crew_pay.service.line_tick_view:PALETTE_SIZE",
    ),
    "color_numbers": (
        "foms.services.installer_pay.line_tick_view:color_numbers",
        "foms.areas.crew_pay.service.line_tick_view:color_numbers",
    ),
    # line_types
    "AsCase": ("foms.services.installer_pay.line_types:AsCase", "foms.areas.crew_pay.schemas.line_types:AsCase"),
    "REASON_AS_CHECK": (
        "foms.services.installer_pay.line_types:REASON_AS_CHECK",
        "foms.areas.crew_pay.schemas.line_types:REASON_AS_CHECK",
    ),
    "REASON_AS_PAY_DECIDE": (
        "foms.services.installer_pay.line_types:REASON_AS_PAY_DECIDE",
        "foms.areas.crew_pay.schemas.line_types:REASON_AS_PAY_DECIDE",
    ),
    # lines
    "AsConfirm": ("foms.services.installer_pay.lines:AsConfirm", "foms.areas.crew_pay.schemas.line_types:AsConfirm"),
    "Dismissal": ("foms.services.installer_pay.lines:Dismissal", "foms.areas.crew_pay.schemas.line_types:Dismissal"),
    "ItemIn": ("foms.services.installer_pay.lines:ItemIn", "foms.areas.crew_pay.schemas.line_types:ItemIn"),
    "LineOverride": (
        "foms.services.installer_pay.lines:LineOverride",
        "foms.areas.crew_pay.schemas.line_types:LineOverride",
    ),
    "OrderIn": ("foms.services.installer_pay.lines:OrderIn", "foms.areas.crew_pay.schemas.line_types:OrderIn"),
    "REASON_AS_NAME_ON_MAIN": (
        "foms.services.installer_pay.lines:REASON_AS_NAME_ON_MAIN",
        "foms.areas.crew_pay.schemas.line_types:REASON_AS_NAME_ON_MAIN",
    ),
    "REASON_NAME_SPLIT_FAILED": (
        "foms.services.installer_pay.lines:REASON_NAME_SPLIT_FAILED",
        "foms.areas.crew_pay.schemas.line_types:REASON_NAME_SPLIT_FAILED",
    ),
    "REASON_NOT_INSTALL": (
        "foms.services.installer_pay.lines:REASON_NOT_INSTALL",
        "foms.areas.crew_pay.schemas.line_types:REASON_NOT_INSTALL",
    ),
    "REASON_NO_CATEGORY": (
        "foms.services.installer_pay.lines:REASON_NO_CATEGORY",
        "foms.areas.crew_pay.schemas.line_types:REASON_NO_CATEGORY",
    ),
    "REASON_NO_DATE": (
        "foms.services.installer_pay.lines:REASON_NO_DATE",
        "foms.areas.crew_pay.schemas.line_types:REASON_NO_DATE",
    ),
    "REASON_NO_ITEMS": (
        "foms.services.installer_pay.lines:REASON_NO_ITEMS",
        "foms.areas.crew_pay.schemas.line_types:REASON_NO_ITEMS",
    ),
    "REASON_NO_WORKER": (
        "foms.services.installer_pay.lines:REASON_NO_WORKER",
        "foms.areas.crew_pay.schemas.line_types:REASON_NO_WORKER",
    ),
    "REASON_ORPHAN_OVERRIDE": (
        "foms.services.installer_pay.lines:REASON_ORPHAN_OVERRIDE",
        "foms.areas.crew_pay.schemas.line_types:REASON_ORPHAN_OVERRIDE",
    ),
    "REASON_UNKNOWN_NAME": (
        "foms.services.installer_pay.lines:REASON_UNKNOWN_NAME",
        "foms.areas.crew_pay.schemas.line_types:REASON_UNKNOWN_NAME",
    ),
    "REASON_WORKERS_CHANGED": (
        "foms.services.installer_pay.lines:REASON_WORKERS_CHANGED",
        "foms.areas.crew_pay.schemas.line_types:REASON_WORKERS_CHANGED",
    ),
    "REASON_ZERO_UNITS": (
        "foms.services.installer_pay.lines:REASON_ZERO_UNITS",
        "foms.areas.crew_pay.schemas.line_types:REASON_ZERO_UNITS",
    ),
    "Roster": ("foms.services.installer_pay.lines:Roster", "foms.areas.crew_pay.schemas.line_types:Roster"),
    "as_workers_changed": (
        "foms.services.installer_pay.lines:as_workers_changed",
        "foms.areas.crew_pay.service.order_input:as_workers_changed",
    ),
    "build_lines": ("foms.services.installer_pay.lines:build_lines", "foms.areas.crew_pay.service.lines:build_lines"),
    "to_fraction": ("foms.services.installer_pay.lines:to_fraction", "foms.areas.crew_pay.service.units:to_fraction"),
    # live_cache
    "live_cache": ("foms.services.installer_pay.live_cache", "foms.areas.crew_pay.service.live_cache"),
    "LIVE_KEPT": ("foms.services.installer_pay.live_cache:_CACHE", "foms.areas.crew_pay.service.live_cache:_LIVE"),
    # month_extras
    "_missing_entry_ids": (
        "foms.services.installer_pay.month_extras:_missing_entry_ids",
        "foms.areas.crew_pay.service.month_extras:_missing_entry_ids",
    ),
    "decorate_people": (
        "foms.services.installer_pay.month_extras:decorate_people",
        "foms.areas.crew_pay.service.month_extras:decorate_people",
    ),
    "status_filter": (
        "foms.services.installer_pay.month_extras:status_filter",
        "foms.areas.crew_pay.service.month_extras:status_filter",
    ),
    # month_view
    "_order_in": (
        "foms.services.installer_pay.month_view:_order_in",
        "foms.areas.crew_pay.service.month_view:_order_in",
    ),
    "_people_rows": (
        "foms.services.installer_pay.month_view:_people_rows",
        "foms.areas.crew_pay.service.month_view:_people_rows",
    ),
    "month_view": ("foms.services.installer_pay.month_view", "foms.areas.crew_pay.service.month_view"),
    "day_closing": ("foms.services.installer_pay.day_closing", "foms.areas.crew_pay.service.day_closing"),
    # names
    "names_for_item": (
        "foms.services.installer_pay.names:names_for_item",
        "foms.areas.crew_pay.service.names:names_for_item",
    ),
    "norm_name": ("foms.services.installer_pay.names:norm_name", "foms.areas.crew_pay.schemas.worker_key:norm_name"),
    "split_name": ("foms.services.installer_pay.names:split_name", "foms.areas.crew_pay.service.names:split_name"),
    # order_input
    "item_height_mm": (
        "foms.services.installer_pay.order_input:item_height_mm",
        "foms.areas.crew_pay.service.order_input:item_height_mm",
    ),
    "item_width_mm": (
        "foms.services.installer_pay.order_input:item_width_mm",
        "foms.areas.crew_pay.service.order_input:item_width_mm",
    ),
    "order_from_structured": (
        "foms.services.installer_pay.order_input:order_from_structured",
        "foms.areas.crew_pay.service.order_input:order_from_structured",
    ),
    # phone_daily
    "MSG_NO_DAY": ("foms.services.installer_pay.phone_daily:MSG_NO_DAY", "foms.areas.crew_pay.service.phone_daily:MSG_NO_DAY"),
    # phone_view
    "phone_view": ("foms.services.installer_pay.phone_view", "foms.areas.crew_pay.service.phone_view"),
    # phone_view_lines
    "_day_lines": (
        "foms.services.installer_pay.phone_view_lines:_day_lines",
        "foms.areas.crew_pay.service.phone_view_lines:_day_lines",
    ),
    # remake_lines
    "decided_total": (
        "foms.services.installer_pay.remake_lines:decided_total",
        "foms.areas.crew_pay.service.remake_lines:decided_total",
    ),
    "is_remake_item": (
        "foms.services.installer_pay.remake_lines:is_remake_item",
        "foms.areas.crew_pay.service.remake_lines:is_remake_item",
    ),
    "remake_item_keys": (
        "foms.services.installer_pay.remake_lines:remake_item_keys",
        "foms.areas.crew_pay.service.remake_lines:remake_item_keys",
    ),
    "remake_open_info": (
        "foms.services.installer_pay.remake_lines:remake_open_info",
        "foms.areas.crew_pay.service.remake_lines:remake_open_info",
    ),
    "remake_visits_from": (
        "foms.services.installer_pay.remake_lines:remake_visits_from",
        "foms.areas.crew_pay.service.remake_lines:remake_visits_from",
    ),
    # settings
    "SETTINGS_KEY": (
        "foms.services.installer_pay.settings:SETTINGS_KEY",
        "foms.areas.crew_pay.schemas.settings_key:SETTINGS_KEY",
    ),
    "settings": ("foms.services.installer_pay.settings", "foms.areas.crew_pay.service.settings"),
    # settings_phone
    "MSG_PHONE_HIDDEN": (
        "foms.services.installer_pay.settings_phone:MSG_PHONE_HIDDEN",
        "foms.areas.crew_pay.service.settings_phone:MSG_PHONE_HIDDEN",
    ),
    "phone_is_hidden": (
        "foms.services.installer_pay.settings_phone:phone_is_hidden",
        "foms.areas.crew_pay.service.settings_phone:phone_is_hidden",
    ),
    "worker_account_choices": (
        "foms.services.installer_pay.settings_phone:worker_account_choices",
        "foms.areas.crew_pay.service.settings_phone:worker_account_choices",
    ),
    # sized
    "REASON_SIZE_CHECK": (
        "foms.services.installer_pay.sized:REASON_SIZE_CHECK",
        "foms.areas.crew_pay.schemas.line_types:REASON_SIZE_CHECK",
    ),
    "sized_price": ("foms.services.installer_pay.sized:sized_price", "foms.areas.crew_pay.service.sized:sized_price"),
    # statements
    "add_filled_units": (
        "foms.services.installer_pay.statements:add_filled_units",
        "foms.areas.crew_pay.service.statements:add_filled_units",
    ),
    "person_fingerprint": (
        "foms.services.installer_pay.statements:person_fingerprint",
        "foms.areas.crew_pay.service.statements:person_fingerprint",
    ),
    # installer_pay_inquiry_notice
    "notify_inquiry_answered": (
        "foms.services.notifications.installer_pay_inquiry_notice:notify_inquiry_answered",
        "foms.areas.crew_pay.service.inquiry_notice:notify_inquiry_answered",
    ),
    "notify_inquiry_created": (
        "foms.services.notifications.installer_pay_inquiry_notice:notify_inquiry_created",
        "foms.areas.crew_pay.service.inquiry_notice:notify_inquiry_created",
    ),
    # installer_pay
    "reset_linked_cache_for_tests": (
        "foms.web.installer_pay:reset_linked_cache_for_tests",
        "foms.web.installer_pay:reset_linked_cache_for_tests",
    ),
}

_PATCHES: dict[str, tuple[str, str]] = {
    # 폰 화면의 5분 기억이 보는 시계
    "live_clock": ("foms.services.installer_pay.live_cache:_now", "time:monotonic"),
    # 문의 주소가 부르는 줄 확인과 알림
    "assert_my_line": (
        "foms.services.installer_pay.inquiry_lines:assert_my_line",
        "foms.areas.crew_pay.routes.inquiries:assert_my_line",
    ),
    "notify_inquiry_created": (
        "foms.services.notifications.installer_pay_inquiry_notice:notify_inquiry_created",
        "foms.areas.crew_pay.routes.inquiries:notify_inquiry_created",
    ),
    "notify_inquiry_answered": (
        "foms.services.notifications.installer_pay_inquiry_notice:notify_inquiry_answered",
        "foms.areas.crew_pay.routes.inquiries:notify_inquiry_answered",
    ),
}

_FILES: dict[str, tuple[str, str]] = {
    # templates · static 아래 경로
    "MY_TEMPLATE": ("installer_pay/my_statement.html", "crew_pay/my.html"),
    "MY_SCRIPT": ("js/installer_pay/my-statement.js", "dist/crew-pay-my.js"),
    # 저장소 뿌리에서 본 경로. 묶은 CSS 는 빈칸이 줄어 있어 글씨 크기는 원본에서 본다.
    "MY_STYLE_SOURCE": ("static/css/contexts/installer_pay/my-statement.css", "frontend/crew_pay/my.css"),
}

_TABLE = AreaPaths("crew_pay", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """시험이 바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def live_months_kept() -> int:
    """폰 화면의 5분 기억에 지금 들어 있는 달이 몇 개인지 준다."""
    kept = _TABLE.get("LIVE_KEPT")
    return len(getattr(kept, "_kept", kept))
