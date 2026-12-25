"""출고 일정판 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import importlib
from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE = {
    "as_note_choices": (
        "foms.services.shipment.as_note:as_note_choices",
        "foms.areas.ship_board.service.as_note:as_note_choices",
    ),
    "as_note_text": (
        "foms.services.shipment.as_note:as_note_text",
        "foms.areas.ship_board.service.as_note:as_note_text",
    ),
    "balance_paid": (
        "foms.services.shipment.balance_badge:balance_paid",
        "foms.areas.ship_board.service.balance_badge:balance_paid",
    ),
    "day_worker_names": (
        "foms.services.shipment.phone_rows:day_worker_names",
        "foms.areas.ship_board.service.phone_rows:day_worker_names",
    ),
    "load_change_notices": (
        "foms.services.shipment.phone_rows:load_change_notices",
        "foms.areas.ship_board.service.phone_rows:load_change_notices",
    ),
    "mine_pairs": (
        "foms.services.shipment.phone_rows:mine_pairs",
        "foms.areas.ship_board.service.phone_rows:mine_pairs",
    ),
    "not_my_day": (
        "foms.services.shipment.phone_rows:not_my_day",
        "foms.areas.ship_board.service.phone_rows:not_my_day",
    ),
    "time_sort_key": (
        "foms.services.shipment.phone_rows:time_sort_key",
        "foms.areas.ship_board.service.phone_rows:time_sort_key",
    ),
    "time_tone": (
        "foms.services.shipment.phone_rows:time_tone",
        "foms.areas.ship_board.service.phone_rows:time_tone",
    ),
    "phone_scope": (
        "foms.services.shipment.phone_scope:phone_scope",
        "foms.areas.ship_board.service.phone_scope:phone_scope",
    ),
    "table_args": (
        "foms.services.shipment.phone_scope:table_args",
        "foms.areas.ship_board.service.phone_scope:table_args",
    ),
    "team_start": (
        "foms.services.shipment.phone_scope:team_start",
        "foms.areas.ship_board.service.phone_scope:team_start",
    ),
    "READY_LABELS": (
        "foms.services.shipment.readiness:READY_LABELS",
        "foms.areas.ship_board.service.readiness:READY_LABELS",
    ),
    "attach_ship_readiness": (
        "foms.services.shipment.readiness:attach_ship_readiness",
        "foms.areas.ship_board.service.readiness:attach_ship_readiness",
    ),
    "departed_day": (
        "foms.services.shipment.readiness:departed_day",
        "foms.areas.ship_board.service.readiness:departed_day",
    ),
    "is_outsourced": (
        "foms.services.shipment.readiness:is_outsourced",
        "foms.areas.ship_board.service.readiness:is_outsourced",
    ),
    "ready_detail": (
        "foms.services.shipment.readiness:ready_detail",
        "foms.areas.ship_board.service.readiness:ready_detail",
    ),
    "ship_readiness": (
        "foms.services.shipment.readiness:ship_readiness",
        "foms.areas.ship_board.service.readiness:ship_readiness",
    ),
    "HEAD": ("foms.services.shipment.ship_list_download:HEAD", "foms.areas.ship_board.service.list_download:HEAD"),
    "build_shipment_xlsx": (
        "foms.services.shipment.ship_list_download:build_shipment_xlsx",
        "foms.areas.ship_board.service.list_download:build_shipment_xlsx",
    ),
    "day_label": (
        "foms.services.shipment.ship_list_download:day_label",
        "foms.areas.ship_board.service.list_download:day_label",
    ),
    "export_file_names": (
        "foms.services.shipment.ship_list_download:export_file_names",
        "foms.areas.ship_board.service.list_download:export_file_names",
    ),
    "_people_order": (
        "foms.services.shipment.tablet_day_sheet:_people_order",
        "foms.areas.ship_board.service.day_sheet:_people_order",
    ),
    "_prepare_entry": (
        "foms.services.shipment.tablet_day_sheet:_prepare_entry",
        "foms.areas.ship_board.service.day_sheet:_prepare_entry",
    ),
    "_row_workers": (
        "foms.services.shipment.tablet_day_sheet:_row_workers",
        "foms.areas.ship_board.service.day_sheet:_row_workers",
    ),
    "build_tablet_day_sheet": (
        "foms.services.shipment.tablet_day_sheet:build_tablet_day_sheet",
        "foms.areas.ship_board.service.day_sheet:build_tablet_day_sheet",
    ),
    "pc_card_rows": (
        "foms.services.shipment.tablet_day_sheet:pc_card_rows",
        "foms.areas.ship_board.service.day_sheet:pc_card_rows",
    ),
    "attach_shipment_row_kinds": (
        "foms.services.shipment_dashboard_display:attach_shipment_row_kinds",
        "foms.areas.ship_board.service.rows:attach_shipment_row_kinds",
    ),
    "attach_shipment_separate": (
        "foms.services.shipment_dashboard_display:attach_shipment_separate",
        "foms.areas.ship_board.service.rows:attach_shipment_separate",
    ),
    "enrich_shipment_rows": (
        "foms.services.shipment_dashboard_display:enrich_shipment_rows",
        "foms.areas.ship_board.service.rows:enrich_shipment_rows",
    ),
    "shipment_load_text": (
        "foms.services.shipment_dashboard_display:shipment_load_text",
        "foms.areas.ship_board.service.rows:shipment_load_text",
    ),
    "sort_shipment_rows": (
        "foms.services.shipment_dashboard_display:sort_shipment_rows",
        "foms.areas.ship_board.service.rows:sort_shipment_rows",
    ),
    "ShipmentDashboardFilters": (
        "foms.services.shipment_dashboard_filters:ShipmentDashboardFilters",
        "foms.areas.ship_board.schemas.filters:ShipmentDashboardFilters",
    ),
    "parse_shipment_dashboard_filters": (
        "foms.services.shipment_dashboard_filters:parse_shipment_dashboard_filters",
        "foms.areas.ship_board.schemas.filters:parse_shipment_dashboard_filters",
    ),
    "compute_shipment_derived_template_payloads": (
        "foms.services.shipment_read_model:compute_shipment_derived_template_payloads",
        "foms.areas.ship_board.service.read_model:compute_shipment_derived_template_payloads",
    ),
    "compute_shipment_panel_aggregates": (
        "foms.services.shipment_read_model:compute_shipment_panel_aggregates",
        "foms.areas.ship_board.service.read_model:compute_shipment_panel_aggregates",
    ),
    "_SHIPMENT_ROW_COLUMNS": (
        "foms.web.shipment.dashboard:_SHIPMENT_ROW_COLUMNS",
        "foms.areas.ship_board.queries.panel:_SHIPMENT_ROW_COLUMNS",
    ),
    "_hydrate_structured_data": (
        "foms.web.shipment.dashboard:_hydrate_structured_data",
        "foms.areas.ship_board.queries.panel:_hydrate_structured_data",
    ),
    "_partner_pending_orders": (
        "foms.web.shipment.dashboard:_partner_pending_orders",
        "foms.areas.ship_board.queries.panel:_partner_pending_orders",
    ),
    "_preload_schedule_dates": (
        "foms.web.shipment.dashboard:_preload_schedule_dates",
        "foms.areas.ship_board.queries.panel:_preload_schedule_dates",
    ),
    "compute_team_remaining_units_for_date": (
        "foms.web.shipment.dashboard:compute_team_remaining_units_for_date",
        "foms.areas.ship_board.service.team_groups:compute_team_remaining_units_for_date",
    ),
    "is_order_related_to_user": (
        "foms.web.shipment.dashboard:is_order_related_to_user",
        "foms.areas.ship_board.service.page_panel:is_order_related_to_user",
    ),
    "_drawing_tels": (
        "foms.web.shipment.phone_sheet:_drawing_tels",
        "foms.areas.ship_board.service.phone_sheet:_drawing_tels",
    ),
    "_worker_tels": (
        "foms.web.shipment.phone_sheet:_worker_tels",
        "foms.areas.ship_board.service.phone_sheet:_worker_tels",
    ),
    "phone_assign_view": (
        "foms.web.shipment.phone_sheet:phone_assign_view",
        "foms.areas.ship_board.service.phone_sheet:phone_assign_view",
    ),
    "phone_drawings": (
        "foms.web.shipment.phone_sheet:phone_drawings",
        "foms.areas.ship_board.service.phone_sheet:phone_drawings",
    ),
    "_day_part": ("foms.web.shipment.phone_view:_day_part", "foms.areas.ship_board.service.phone_view:_day_part"),
    "_settings_people": (
        "foms.web.shipment.phone_view:_settings_people",
        "foms.areas.ship_board.service.phone_view:_settings_people",
    ),
}

#: 바꿔치기할 때는 이름을 만든 모듈이 아니라 읽어 쓰는 모듈을 적는다.
_PATCHES: dict[str, tuple[str, str]] = {
    # "page:" 이 붙은 것은 일정판 첫 화면이 읽는 자리다. 같은 이름을 세부 창 등 다른 곳에서도 읽어 따로 적는다.
    "page:build_ship_phone": (
        "foms.web.shipment.dashboard:build_ship_phone",
        "foms.areas.ship_board.routes.page:build_ship_phone",
    ),
    "page:build_tablet_day_sheet": (
        "foms.web.shipment.dashboard:build_tablet_day_sheet",
        "foms.areas.ship_board.service.page_tablet:build_tablet_day_sheet",
    ),
    "page:collect_shipment_change_alerts": (
        "foms.web.shipment.dashboard:collect_shipment_change_alerts",
        "foms.areas.ship_board.service.page_rows:collect_shipment_change_alerts",
    ),
    "page:_compute_shipment_team_group_meta": (
        "foms.web.shipment.dashboard:_compute_shipment_team_group_meta",
        "foms.areas.ship_board.service.page_tablet:_compute_shipment_team_group_meta",
    ),
    "page:shipment_pending_requests": (
        "foms.web.shipment.dashboard:shipment_pending_requests",
        "foms.areas.ship_board.service.page_context:shipment_pending_requests",
    ),
    "page:build_request_board": (
        "foms.web.shipment.dashboard:build_request_board",
        "foms.areas.ship_board.service.page_context:build_request_board",
    ),
    "batch_resolve_queue_attachment_preview_items": (
        "foms.web.shipment.phone_sheet:batch_resolve_queue_attachment_preview_items",
        "foms.areas.ship_board.service.phone_sheet:batch_resolve_queue_attachment_preview_items",
    ),
    "can_edit_shipment": (
        "foms.web.shipment.phone_sheet:can_edit_shipment",
        "foms.areas.ship_board.service.phone_sheet:can_edit_shipment",
    ),
    "is_list_freelancer": (
        "foms.web.shipment.phone_sheet:is_list_freelancer",
        "foms.areas.ship_board.service.phone_sheet:is_list_freelancer",
    ),
    "load_erp_shipment_settings": (
        "foms.web.shipment.phone_sheet:load_erp_shipment_settings",
        "foms.areas.ship_board.service.phone_sheet:load_erp_shipment_settings",
    ),
    "unpaid_order_ids": (
        "foms.web.shipment.phone_sheet:unpaid_order_ids",
        "foms.areas.ship_board.service.phone_sheet:unpaid_order_ids",
    ),
    "get_today_kst": ("foms.web.shipment.dashboard:get_today_kst", "foms.areas.ship_board.routes.page:get_today_kst"),
    "collect_shipment_change_alerts": (
        "foms.web.shipment.dashboard:collect_shipment_change_alerts",
        "foms.areas.ship_board.service.tablet_sheet:collect_shipment_change_alerts",
    ),
    "is_order_related_to_user_in_rows": (
        "foms.web.shipment.dashboard:is_order_related_to_user",
        "foms.areas.ship_board.service.page_rows:is_order_related_to_user",
    ),
    "is_order_related_to_user": (
        "foms.web.shipment.dashboard:is_order_related_to_user",
        "foms.areas.ship_board.service.page_panel:is_order_related_to_user",
    ),
    "order_spec_units": (
        "foms.web.shipment.dashboard:order_spec_units",
        "foms.areas.ship_board.service.team_groups:order_spec_units",
    ),
    "compute_team_remaining_units_for_date": (
        "foms.web.shipment.dashboard:compute_team_remaining_units_for_date",
        "foms.areas.ship_board.service.team_groups:compute_team_remaining_units_for_date",
    ),
    "visible_spec_units": (
        "foms.services.shipment.tablet_day_sheet:visible_spec_units",
        "foms.areas.ship_board.service.day_sheet:visible_spec_units",
    ),
}

#: 화면이 싣는 모양 파일. 새 화면은 작은 파일 여럿을 묶어 싣는다.
_FILES = {
    "columns_css": ("css/contexts/shipment/shipment-dashboard-columns.css", "dist/ship-board.css"),
    "load_pick_css": ("css/components/foms-load-pick.css", "dist/ship-board.css"),
    "load_split_css": ("css/components/foms-load-split.css", "dist/ship-board-load.css"),
    "ready_badge_css": ("css/contexts/shipment/ready-badge.css", "dist/ship-board-ready.css"),
    "phone_schedule_css": ("css/contexts/shipment/phone-schedule.css", "dist/ship-board-phone.css"),
    "mobile_css": ("css/components/foms-shipment-mobile.css", "dist/ship-board.css"),
}

_TABLE = AreaPaths("ship_board", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def page_reads(module: str, name: str) -> tuple[ModuleType, str]:
    """첫 화면이 ``name`` 을 읽는 (모듈, 속성 이름)을 준다. 출고가 아닌 화면은 받은 모듈 그대로다."""
    if module == "foms.web.shipment.dashboard":
        return _TABLE.patch_target(f"page:{name}")
    return importlib.import_module(module), name


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
