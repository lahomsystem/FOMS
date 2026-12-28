"""시공 화면 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_FILTERS = "foms.services.construction_dashboard_filters"
_READ = "foms.services.construction_read_model"
_DISPLAY = "foms.services.construction_dashboard_display"
_WORKMODE = "foms.services.construction_workmode_fields"
_REGION = "foms.services.construction.address_region"
_WAIT = "foms.services.construction.pc_list_wait"
_AS_LABEL = "foms.services.orders.as_open_label"
_GLANCE = "foms.services.construction.drawing_glance"
_TABLET = "foms.services.construction.tablet_first"
_CELLS = "foms.services.construction.tablet_first_cells"
_VIEW = "foms.services.construction.tablet_view"
_ABSENT = "foms.services.construction.day_absent"
_PHONE = "foms.services.construction.phone_home"
_PHOTOS = "foms.services.construction.done_photos"
_UNDO = "foms.services.construction.undo_screen"
_AS_DONE = "foms.services.construction.as_visit_done"
_WEB = "foms.web.construction.dashboard"
_NEW = "foms.areas.construction_home"
_NEW_DONE_RECORDS = f"{_NEW}.queries.done_records"
_NEW_ORDERS = f"{_NEW}.queries.orders"
_NEW_PHONE_DAYS = f"{_NEW}.queries.phone_days"
_NEW_PREVIEWS = f"{_NEW}.queries.previews"
_NEW_TABLET_DAYS = f"{_NEW}.queries.tablet_days"
_NEW_PAGE = f"{_NEW}.routes.page"
_NEW_DAYS = f"{_NEW}.schemas.days"
_NEW_FILTERS = f"{_NEW}.schemas.filters"
_NEW_PAGE_VALUES = f"{_NEW}.schemas.page"
_NEW_PREVIEW_ITEMS = f"{_NEW}.schemas.preview_items"
_NEW_STAGES = f"{_NEW}.schemas.stages"
_NEW_ADDRESS_REGION = f"{_NEW}.service.address_region"
_NEW_AS_OPEN_LABEL = f"{_NEW}.service.as_open_label"
_NEW_AS_VISIT_DONE = f"{_NEW}.service.as_visit_done"
_NEW_COUNTS = f"{_NEW}.service.counts"
_NEW_DAY_ABSENT = f"{_NEW}.service.day_absent"
_NEW_DEVICE_PAGE = f"{_NEW}.service.device_page"
_NEW_DONE_PHOTOS = f"{_NEW}.service.done_photos"
_NEW_DRAWING_GLANCE = f"{_NEW}.service.drawing_glance"
_NEW_LIST_PAGE = f"{_NEW}.service.list_page"
_NEW_PC_LIST_WAIT = f"{_NEW}.service.pc_list_wait"
_NEW_PHONE_HOME = f"{_NEW}.service.phone_home"
_NEW_ROWS = f"{_NEW}.service.rows"
_NEW_SCREEN = f"{_NEW}.service.screen"
_NEW_TABLET_CELLS = f"{_NEW}.service.tablet_cells"
_NEW_TABLET_FIRST = f"{_NEW}.service.tablet_first"
_NEW_TABLET_VIEW = f"{_NEW}.service.tablet_view"
_NEW_UNDO_SCREEN = f"{_NEW}.service.undo_screen"
_NEW_WORKMODE_FIELDS = f"{_NEW}.service.workmode_fields"

_CODE = {
    # 주소에 붙은 거르는 값
    "ConstructionDashboardFilters": (f"{_FILTERS}:ConstructionDashboardFilters", f"{_NEW_FILTERS}:ConstructionDashboardFilters"),
    "parse_construction_dashboard_filters": (f"{_FILTERS}:parse_construction_dashboard_filters", f"{_NEW_FILTERS}:parse_construction_dashboard_filters"),
    # 목록 조회 · 단계 묶음 · 위쪽 숫자
    "CONSTRUCTION_DASHBOARD_PAGE_SIZE": (f"{_READ}:CONSTRUCTION_DASHBOARD_PAGE_SIZE", f"{_NEW_STAGES}:CONSTRUCTION_DASHBOARD_PAGE_SIZE"),
    "CONSTRUCTION_BROWSE_CAP": (f"{_READ}:CONSTRUCTION_BROWSE_CAP", f"{_NEW_STAGES}:CONSTRUCTION_BROWSE_CAP"),
    "CONSTRUCTION_SEARCH_CAP": (f"{_READ}:CONSTRUCTION_SEARCH_CAP", f"{_NEW_STAGES}:CONSTRUCTION_SEARCH_CAP"),
    "CONSTRUCTION_ACTIVE_STAGE_CODES": (f"{_READ}:CONSTRUCTION_ACTIVE_STAGE_CODES", f"{_NEW_STAGES}:CONSTRUCTION_ACTIVE_STAGE_CODES"),
    "CONSTRUCTION_DONE_STAGE_CODES": (f"{_READ}:CONSTRUCTION_DONE_STAGE_CODES", f"{_NEW_STAGES}:CONSTRUCTION_DONE_STAGE_CODES"),
    "CONSTRUCTION_ALL_STAGE_CODES": (f"{_READ}:CONSTRUCTION_ALL_STAGE_CODES", f"{_NEW_STAGES}:CONSTRUCTION_ALL_STAGE_CODES"),
    "capped_list_total": (f"{_READ}:capped_list_total", f"{_NEW_STAGES}:capped_list_total"),
    "list_sort_for_stage": (f"{_READ}:list_sort_for_stage", f"{_NEW_STAGES}:list_sort_for_stage"),
    "apply_construction_stage_sql_filter": (f"{_READ}:apply_construction_stage_sql_filter", f"{_NEW_ORDERS}:apply_construction_stage_sql_filter"),
    "apply_construction_list_scope_filter": (f"{_READ}:apply_construction_list_scope_filter", f"{_NEW_ORDERS}:apply_construction_list_scope_filter"),
    "compute_construction_kpis_and_badges": (f"{_READ}:compute_construction_kpis_and_badges", f"{_NEW_ORDERS}:compute_construction_kpis_and_badges"),
    "fetch_construction_attachment_counts": (f"{_READ}:fetch_construction_attachment_counts", f"{_NEW_ORDERS}:fetch_construction_attachment_counts"),
    "construction_list_order_clauses": (f"{_READ}:construction_list_order_clauses", f"{_NEW_ORDERS}:construction_list_order_clauses"),
    "paginate_construction_orders": (f"{_READ}:paginate_construction_orders", f"{_NEW_ORDERS}:paginate_construction_orders"),
    "apply_construction_search_filter": (f"{_READ}:apply_construction_search_filter", f"{_NEW_ORDERS}:apply_construction_search_filter"),
    "compute_construction_summary_blob": (f"{_READ}:compute_construction_summary_blob", f"{_NEW_ROWS}:compute_construction_summary_blob"),
    "build_construction_process_steps": (f"{_READ}:build_construction_process_steps", f"{_NEW_ROWS}:build_construction_process_steps"),
    # 미리 볼 그림 · 목록 한 줄
    "DRAWING_WAIT_STAGE_CODES": (f"{_DISPLAY}:DRAWING_WAIT_STAGE_CODES", f"{_NEW_STAGES}:DRAWING_WAIT_STAGE_CODES"),
    "DRAWING_WAIT_LABEL": (f"{_DISPLAY}:DRAWING_WAIT_LABEL", f"{_NEW_STAGES}:DRAWING_WAIT_LABEL"),
    "MEASURE_WAIT_STAGE_CODES": (f"{_DISPLAY}:MEASURE_WAIT_STAGE_CODES", f"{_NEW_STAGES}:MEASURE_WAIT_STAGE_CODES"),
    "MEASURE_WAIT_LABEL": (f"{_DISPLAY}:MEASURE_WAIT_LABEL", f"{_NEW_STAGES}:MEASURE_WAIT_LABEL"),
    "WAIT_LABELS": (f"{_DISPLAY}:WAIT_LABELS", f"{_NEW_STAGES}:WAIT_LABELS"),
    "wait_label_for_stage": (f"{_DISPLAY}:wait_label_for_stage", f"{_NEW_STAGES}:wait_label_for_stage"),
    "construction_stage_badge_modifier": (f"{_DISPLAY}:construction_stage_badge_modifier", f"{_NEW_STAGES}:construction_stage_badge_modifier"),
    "_IMAGE_SUFFIXES": (f"{_DISPLAY}:_IMAGE_SUFFIXES", f"{_NEW_PREVIEW_ITEMS}:_IMAGE_SUFFIXES"),
    "_DRAWING_CATEGORIES": (f"{_DISPLAY}:_DRAWING_CATEGORIES", f"{_NEW_PREVIEW_ITEMS}:DRAWING_CATEGORIES"),
    "_MEASUREMENT_CATEGORIES": (f"{_DISPLAY}:_MEASUREMENT_CATEGORIES", f"{_NEW_PREVIEW_ITEMS}:MEASUREMENT_CATEGORIES"),
    "_ATTACHMENT_CATEGORIES": (f"{_DISPLAY}:_ATTACHMENT_CATEGORIES", f"{_NEW_PREVIEW_ITEMS}:_ATTACHMENT_CATEGORIES"),
    "_MAX_PREVIEW_COUNT": (f"{_DISPLAY}:_MAX_PREVIEW_COUNT", f"{_NEW_PREVIEW_ITEMS}:MAX_PREVIEW_COUNT"),
    "_preview_categories": (f"{_DISPLAY}:_preview_categories", f"{_NEW_PREVIEW_ITEMS}:preview_categories"),
    "_is_image_filename": (f"{_DISPLAY}:_is_image_filename", f"{_NEW_PREVIEW_ITEMS}:_is_image_filename"),
    "_is_image_file_entry": (f"{_DISPLAY}:_is_image_file_entry", f"{_NEW_PREVIEW_ITEMS}:_is_image_file_entry"),
    "_url_from_file_entry": (f"{_DISPLAY}:_url_from_file_entry", f"{_NEW_PREVIEW_ITEMS}:url_from_file_entry"),
    "_NON_DRAWING_KEY_MARKERS": (f"{_DISPLAY}:_NON_DRAWING_KEY_MARKERS", f"{_NEW_PREVIEW_ITEMS}:_NON_DRAWING_KEY_MARKERS"),
    "_is_drawing_file_entry": (f"{_DISPLAY}:_is_drawing_file_entry", f"{_NEW_PREVIEW_ITEMS}:is_drawing_file_entry"),
    "_thumb_url_from_attachment": (f"{_DISPLAY}:_thumb_url_from_attachment", f"{_NEW_PREVIEW_ITEMS}:_thumb_url_from_attachment"),
    "_view_url_from_attachment": (f"{_DISPLAY}:_view_url_from_attachment", f"{_NEW_PREVIEW_ITEMS}:_view_url_from_attachment"),
    "_preview_item_from_file_entry": (f"{_DISPLAY}:_preview_item_from_file_entry", f"{_NEW_PREVIEW_ITEMS}:preview_item_from_file_entry"),
    "_preview_item_from_attachment": (f"{_DISPLAY}:_preview_item_from_attachment", f"{_NEW_PREVIEW_ITEMS}:preview_item_from_attachment"),
    "_collect_preview_items": (f"{_DISPLAY}:_collect_preview_items", f"{_NEW_PREVIEWS}:collect_preview_items"),
    "count_preview_attachments": (f"{_DISPLAY}:count_preview_attachments", f"{_NEW_PREVIEWS}:count_preview_attachments"),
    "build_construction_preview_attachments_map": (f"{_DISPLAY}:build_construction_preview_attachments_map", f"{_NEW_PREVIEWS}:build_construction_preview_attachments_map"),
    "enrich_construction_mobile_rows": (f"{_DISPLAY}:enrich_construction_mobile_rows", f"{_NEW_ROWS}:enrich_construction_mobile_rows"),
    "build_construction_row_dtos": (f"{_DISPLAY}:build_construction_row_dtos", f"{_NEW_ROWS}:build_construction_row_dtos"),
    # 원래 있던 함수다. 줄을 만드는 모듈이 부르는 이름으로 찾는다.
    "_display_stage_for_order": (f"{_DISPLAY}:_display_stage_for_order", f"{_NEW_ROWS}:construction_display_stage"),
    # 제품 이름과 규격 글
    "_workmode_display_fields": (f"{_WORKMODE}:_workmode_display_fields", f"{_NEW_WORKMODE_FIELDS}:workmode_display_fields"),
    # 주소에서 지역 이름
    "REGION_OTHER": (f"{_REGION}:REGION_OTHER", f"{_NEW_ADDRESS_REGION}:REGION_OTHER"),
    "_METRO": (f"{_REGION}:_METRO", f"{_NEW_ADDRESS_REGION}:_METRO"),
    "REGION_GWANGJU_METRO": (f"{_REGION}:REGION_GWANGJU_METRO", f"{_NEW_ADDRESS_REGION}:REGION_GWANGJU_METRO"),
    "_PROVINCES": (f"{_REGION}:_PROVINCES", f"{_NEW_ADDRESS_REGION}:_PROVINCES"),
    "_CITY_RE": (f"{_REGION}:_CITY_RE", f"{_NEW_ADDRESS_REGION}:_CITY_RE"),
    "_POSTCODE_RE": (f"{_REGION}:_POSTCODE_RE", f"{_NEW_ADDRESS_REGION}:_POSTCODE_RE"),
    "_DONG_RE": (f"{_REGION}:_DONG_RE", f"{_NEW_ADDRESS_REGION}:_DONG_RE"),
    "_BUILDING_DONG_HEADS": (f"{_REGION}:_BUILDING_DONG_HEADS", f"{_NEW_ADDRESS_REGION}:_BUILDING_DONG_HEADS"),
    "_PAREN_RE": (f"{_REGION}:_PAREN_RE", f"{_NEW_ADDRESS_REGION}:_PAREN_RE"),
    "_GWANGJU_DISTRICTS": (f"{_REGION}:_GWANGJU_DISTRICTS", f"{_NEW_ADDRESS_REGION}:_GWANGJU_DISTRICTS"),
    "_SEOUL_GU": (f"{_REGION}:_SEOUL_GU", f"{_NEW_ADDRESS_REGION}:_SEOUL_GU"),
    "_CITY_NAMES": (f"{_REGION}:_CITY_NAMES", f"{_NEW_ADDRESS_REGION}:_CITY_NAMES"),
    "_TOWN_CITY": (f"{_REGION}:_TOWN_CITY", f"{_NEW_ADDRESS_REGION}:_TOWN_CITY"),
    "_LOOSE_NAMES": (f"{_REGION}:_LOOSE_NAMES", f"{_NEW_ADDRESS_REGION}:_LOOSE_NAMES"),
    "_loose_city": (f"{_REGION}:_loose_city", f"{_NEW_ADDRESS_REGION}:_loose_city"),
    "_seoul_gu": (f"{_REGION}:_seoul_gu", f"{_NEW_ADDRESS_REGION}:_seoul_gu"),
    "_address_tokens": (f"{_REGION}:_address_tokens", f"{_NEW_ADDRESS_REGION}:_address_tokens"),
    "address_city": (f"{_REGION}:address_city", f"{_NEW_ADDRESS_REGION}:address_city"),
    "_dong_token": (f"{_REGION}:_dong_token", f"{_NEW_ADDRESS_REGION}:_dong_token"),
    "address_dong": (f"{_REGION}:address_dong", f"{_NEW_ADDRESS_REGION}:address_dong"),
    # PC 목록에 더하는 시공 전 집
    "PC_WAIT_STAGE_CODES": (f"{_WAIT}:PC_WAIT_STAGE_CODES", f"{_NEW_STAGES}:PC_WAIT_STAGE_CODES"),
    "scheduled_wait_ids": (f"{_WAIT}:scheduled_wait_ids", f"{_NEW_ORDERS}:scheduled_wait_ids"),
    "wish_dates_for": (f"{_WAIT}:wish_dates_for", f"{_NEW_PC_LIST_WAIT}:wish_dates_for"),
    "mark_wish_dates": (f"{_WAIT}:mark_wish_dates", f"{_NEW_PC_LIST_WAIT}:mark_wish_dates"),
    # AS 띠의 글
    "AS_OPEN_LABEL": (f"{_AS_LABEL}:AS_OPEN_LABEL", f"{_NEW_AS_OPEN_LABEL}:AS_OPEN_LABEL"),
    "open_as_label": (f"{_AS_LABEL}:open_as_label", f"{_NEW_AS_OPEN_LABEL}:open_as_label"),
    "as_view_flags": (f"{_AS_LABEL}:as_view_flags", f"{_NEW_AS_OPEN_LABEL}:as_view_flags"),
    # 도면 한 줄 요약
    "HOTFIX_RECENT_DAYS": (f"{_GLANCE}:HOTFIX_RECENT_DAYS", f"{_NEW_DRAWING_GLANCE}:HOTFIX_RECENT_DAYS"),
    "_kst_date": (f"{_GLANCE}:_kst_date", f"{_NEW_DRAWING_GLANCE}:_kst_date"),
    "_md": (f"{_GLANCE}:_md", f"{_NEW_DRAWING_GLANCE}:_md"),
    "drawing_glance": (f"{_GLANCE}:drawing_glance", f"{_NEW_DRAWING_GLANCE}:drawing_glance"),
    # 태블릿 첫 화면
    "STRIP_DAYS": (f"{_TABLET}:STRIP_DAYS", f"{_NEW_DAYS}:STRIP_DAYS"),
    "DAY_ROWS_CAP": (f"{_TABLET}:DAY_ROWS_CAP", f"{_NEW_DAYS}:DAY_ROWS_CAP"),
    "_DATE_RE": (f"{_TABLET}:_DATE_RE", f"{_NEW_DAYS}:_DATE_RE"),
    "UNDATED_KEY": (f"{_TABLET}:UNDATED_KEY", f"{_NEW_DAYS}:UNDATED_KEY"),
    "_KINDS": (f"{_TABLET}:_KINDS", f"{_NEW_DAYS}:_KINDS"),
    "REMAKE_KIND": (f"{_TABLET}:REMAKE_KIND", f"{_NEW_DAYS}:REMAKE_KIND"),
    "schedule_kinds": (f"{_TABLET}:schedule_kinds", f"{_NEW_DAYS}:schedule_kinds"),
    "_PAIR_ORDER": (f"{_TABLET}:_PAIR_ORDER", f"{_NEW_DAYS}:PAIR_ORDER"),
    "_PAIR_JOIN": (f"{_TABLET}:_PAIR_JOIN", f"{_NEW_DAYS}:PAIR_JOIN"),
    "_PAIR_KIND": (f"{_TABLET}:_PAIR_KIND", f"{_NEW_DAYS}:PAIR_KIND"),
    "_PAIR_KIND_REMAKE": (f"{_TABLET}:_PAIR_KIND_REMAKE", f"{_NEW_DAYS}:PAIR_KIND_REMAKE"),
    "_DayRow": (f"{_TABLET}:_DayRow", f"{_NEW_DAYS}:DayRow"),
    "parse_day": (f"{_TABLET}:parse_day", f"{_NEW_DAYS}:parse_day"),
    "strip_dates": (f"{_TABLET}:strip_dates", f"{_NEW_DAYS}:strip_dates"),
    "_ONE": (f"{_TABLET}:_ONE", f"{_NEW_TABLET_DAYS}:_ONE"),
    "_ZERO": (f"{_TABLET}:_ZERO", f"{_NEW_TABLET_DAYS}:_ZERO"),
    "_day_pairs": (f"{_TABLET}:_day_pairs", f"{_NEW_TABLET_DAYS}:day_pairs"),
    "scope_conditions": (f"{_TABLET}:scope_conditions", f"{_NEW_TABLET_DAYS}:scope_conditions"),
    "undated_conditions": (f"{_TABLET}:undated_conditions", f"{_NEW_TABLET_DAYS}:undated_conditions"),
    "count_houses_by_date": (f"{_TABLET}:count_houses_by_date", f"{_NEW_TABLET_DAYS}:count_houses_by_date"),
    "fetch_undated_orders": (f"{_TABLET}:fetch_undated_orders", f"{_NEW_TABLET_DAYS}:fetch_undated_orders"),
    "fetch_day_orders": (f"{_TABLET}:fetch_day_orders", f"{_NEW_TABLET_DAYS}:fetch_day_orders"),
    "_sd": (f"{_TABLET}:_sd", f"{_NEW_TABLET_FIRST}:_sd"),
    "_product_text": (f"{_TABLET}:_product_text", f"{_NEW_TABLET_FIRST}:_product_text"),
    "build_row_view": (f"{_TABLET}:build_row_view", f"{_NEW_TABLET_FIRST}:build_row_view"),
    "row_is_wish": (f"{_TABLET}:row_is_wish", f"{_NEW_TABLET_FIRST}:row_is_wish"),
    "time_sort_key": (f"{_TABLET}:time_sort_key", f"{_NEW_TABLET_FIRST}:time_sort_key"),
    "build_day_section": (f"{_TABLET}:build_day_section", f"{_NEW_TABLET_FIRST}:build_day_section"),
    "_day_meta": (f"{_TABLET}:_day_meta", f"{_NEW_TABLET_FIRST}:_day_meta"),
    "resolve_default_worker": (f"{_TABLET}:resolve_default_worker", f"{_NEW_TABLET_FIRST}:resolve_default_worker"),
    "_worker_options": (f"{_TABLET}:_worker_options", f"{_NEW_TABLET_FIRST}:_worker_options"),
    "build_tablet_first": (f"{_TABLET}:build_tablet_first", f"{_NEW_TABLET_FIRST}:build_tablet_first"),
    # 태블릿 첫 화면의 칸
    "PRODUCTION_STAGE_CODES": (f"{_CELLS}:PRODUCTION_STAGE_CODES", f"{_NEW_TABLET_CELLS}:PRODUCTION_STAGE_CODES"),
    "CONFIRM_STAGE_CODES": (f"{_CELLS}:CONFIRM_STAGE_CODES", f"{_NEW_TABLET_CELLS}:CONFIRM_STAGE_CODES"),
    "_CLOCK_RE": (f"{_CELLS}:_CLOCK_RE", f"{_NEW_TABLET_CELLS}:_CLOCK_RE"),
    "_time_fields": (f"{_CELLS}:_time_fields", f"{_NEW_TABLET_CELLS}:time_fields"),
    "_district_split": (f"{_CELLS}:_district_split", f"{_NEW_TABLET_CELLS}:district_split"),
    "_packing_fields": (f"{_CELLS}:_packing_fields", f"{_NEW_TABLET_CELLS}:_packing_fields"),
    "_drawing_fields": (f"{_CELLS}:_drawing_fields", f"{_NEW_TABLET_CELLS}:drawing_fields"),
    "production_progress": (f"{_CELLS}:production_progress", f"{_NEW_TABLET_CELLS}:production_progress"),
    "production_note": (f"{_CELLS}:production_note", f"{_NEW_TABLET_CELLS}:production_note"),
    "_stage_label": (f"{_CELLS}:_stage_label", f"{_NEW_TABLET_CELLS}:stage_label"),
    "_ship_cell": (f"{_CELLS}:_ship_cell", f"{_NEW_TABLET_CELLS}:ship_cell"),
    # 태블릿 상세
    "tablet_mode": (f"{_VIEW}:tablet_mode", f"{_NEW_TABLET_VIEW}:tablet_mode"),
    "day_label": (f"{_VIEW}:day_label", f"{_NEW_TABLET_VIEW}:day_label"),
    "ROW_IS_WISH_ATTR": (f"{_VIEW}:ROW_IS_WISH_ATTR", f"{_NEW_TABLET_VIEW}:ROW_IS_WISH_ATTR"),
    "ROW_WISH_TIME_ATTR": (f"{_VIEW}:ROW_WISH_TIME_ATTR", f"{_NEW_TABLET_VIEW}:ROW_WISH_TIME_ATTR"),
    "resolve_focus_day": (f"{_VIEW}:resolve_focus_day", f"{_NEW_TABLET_VIEW}:resolve_focus_day"),
    "day_row_kinds": (f"{_VIEW}:day_row_kinds", f"{_NEW_TABLET_VIEW}:day_row_kinds"),
    "build_detail": (f"{_VIEW}:build_detail", f"{_NEW_TABLET_VIEW}:build_detail"),
    "mark_wish_rows": (f"{_VIEW}:mark_wish_rows", f"{_NEW_TABLET_VIEW}:mark_wish_rows"),
    "build_undated": (f"{_VIEW}:build_undated", f"{_NEW_TABLET_VIEW}:build_undated"),
    "annotate_rows": (f"{_VIEW}:annotate_rows", f"{_NEW_TABLET_VIEW}:annotate_rows"),
    # 그날 쉬는 사람
    "absent_pairs": (f"{_ABSENT}:absent_pairs", f"{_NEW_DAY_ABSENT}:absent_pairs"),
    "drop_absent_days": (f"{_ABSENT}:drop_absent_days", f"{_NEW_DAY_ABSENT}:drop_absent_days"),
    # 휴대폰 첫 화면
    "count_week": (f"{_PHONE}:count_week", f"{_NEW_PHONE_DAYS}:count_week"),
    "find_next_day": (f"{_PHONE}:find_next_day", f"{_NEW_PHONE_DAYS}:find_next_day"),
    "COMPACT_OVER": (f"{_PHONE}:COMPACT_OVER", f"{_NEW_PHONE_HOME}:COMPACT_OVER"),
    "DAY_ROWS_LIMIT": (f"{_PHONE}:DAY_ROWS_LIMIT", f"{_NEW_PHONE_HOME}:DAY_ROWS_LIMIT"),
    "AFTER_PHOTOS_REQUIRED": (f"{_PHONE}:AFTER_PHOTOS_REQUIRED", f"{_NEW_PHONE_HOME}:AFTER_PHOTOS_REQUIRED"),
    "PHASE_LABELS": (f"{_PHONE}:PHASE_LABELS", f"{_NEW_PHONE_HOME}:PHASE_LABELS"),
    "_STAGE_TO_PHASE": (f"{_PHONE}:_STAGE_TO_PHASE", f"{_NEW_PHONE_HOME}:_STAGE_TO_PHASE"),
    "_RING_GAP": (f"{_PHONE}:_RING_GAP", f"{_NEW_PHONE_HOME}:_RING_GAP"),
    "date_label": (f"{_PHONE}:date_label", f"{_NEW_PHONE_HOME}:date_label"),
    "week_dates": (f"{_PHONE}:week_dates", f"{_NEW_PHONE_HOME}:week_dates"),
    "_evidence": (f"{_PHONE}:_evidence", f"{_NEW_PHONE_HOME}:_evidence"),
    "_day_items_done": (f"{_PHONE}:_day_items_done", f"{_NEW_PHONE_HOME}:_day_items_done"),
    "as_cycle_completed": (f"{_PHONE}:as_cycle_completed", f"{_NEW_PHONE_HOME}:as_cycle_completed"),
    "_raw_card": (f"{_PHONE}:_raw_card", f"{_NEW_PHONE_HOME}:_raw_card"),
    "_mark_as_day": (f"{_PHONE}:_mark_as_day", f"{_NEW_PHONE_HOME}:_mark_as_day"),
    "_settle_phase": (f"{_PHONE}:_settle_phase", f"{_NEW_PHONE_HOME}:_settle_phase"),
    "build_day_cards": (f"{_PHONE}:build_day_cards", f"{_NEW_PHONE_HOME}:build_day_cards"),
    "_ring": (f"{_PHONE}:_ring", f"{_NEW_PHONE_HOME}:_ring"),
    "_drop_other_days": (f"{_PHONE}:_drop_other_days", f"{_NEW_PHONE_HOME}:_drop_other_days"),
    "build_phone_home": (f"{_PHONE}:build_phone_home", f"{_NEW_PHONE_HOME}:build_phone_home"),
    # 끝난 집 사진
    "_ids": (f"{_PHOTOS}:_ids", f"{_NEW_DONE_PHOTOS}:_ids"),
    "_view": (f"{_PHOTOS}:_view", f"{_NEW_DONE_PHOTOS}:_view"),
    "_evidences": (f"{_PHOTOS}:_evidences", f"{_NEW_DONE_PHOTOS}:_evidences"),
    "mark_signatures": (f"{_PHOTOS}:mark_signatures", f"{_NEW_DONE_PHOTOS}:mark_signatures"),
    "build_done_photos": (f"{_PHOTOS}:build_done_photos", f"{_NEW_DONE_PHOTOS}:build_done_photos"),
    # 취소 단추
    "FAILED_LIMIT": (f"{_UNDO}:FAILED_LIMIT", f"{_NEW_UNDO_SCREEN}:FAILED_LIMIT"),
    "_KST": (f"{_UNDO}:_KST", f"{_NEW_UNDO_SCREEN}:_KST"),
    "attach_undo": (f"{_UNDO}:attach_undo", f"{_NEW_UNDO_SCREEN}:attach_undo"),
    "failed_today": (f"{_UNDO}:failed_today", f"{_NEW_UNDO_SCREEN}:failed_today"),
    # AS 방문 완료
    "STATE_OPEN": (f"{_AS_DONE}:STATE_OPEN", f"{_NEW_AS_VISIT_DONE}:STATE_OPEN"),
    "STATE_DONE_INSTALLER": (f"{_AS_DONE}:STATE_DONE_INSTALLER", f"{_NEW_AS_VISIT_DONE}:STATE_DONE_INSTALLER"),
    "STATE_DONE_OFFICE": (f"{_AS_DONE}:STATE_DONE_OFFICE", f"{_NEW_AS_VISIT_DONE}:STATE_DONE_OFFICE"),
    "_month_day": (f"{_AS_DONE}:_month_day", f"{_NEW_AS_VISIT_DONE}:_month_day"),
    "_team_short": (f"{_AS_DONE}:_team_short", f"{_NEW_AS_VISIT_DONE}:_team_short"),
    "_plain": (f"{_AS_DONE}:_plain", f"{_NEW_AS_VISIT_DONE}:_plain"),
    "_reception_view": (f"{_AS_DONE}:_reception_view", f"{_NEW_AS_VISIT_DONE}:_reception_view"),
    "_photo_views": (f"{_AS_DONE}:_photo_views", f"{_NEW_AS_VISIT_DONE}:_photo_views"),
    "_load_by_user": (f"{_AS_DONE}:_load_by_user", f"{_NEW_DONE_RECORDS}:load_by_user"),
    "_load_attachments": (f"{_AS_DONE}:_load_attachments", f"{_NEW_DONE_RECORDS}:load_attachments"),
    "build_as_done_view": (f"{_AS_DONE}:build_as_done_view", f"{_NEW_AS_VISIT_DONE}:build_as_done_view"),
    # 시공 화면 주소
    "PAGE_SCOPE_MODULE": (_WEB, f"{_NEW}.queries.list_scope"),
    "_SPLIT_STAGE_CHIPS": (f"{_WEB}:_SPLIT_STAGE_CHIPS", f"{_NEW_LIST_PAGE}:_SPLIT_STAGE_CHIPS"),
    "_phone_mode": (f"{_WEB}:_phone_mode", f"{_NEW_PAGE_VALUES}:phone_mode"),
    "_phone_site": (f"{_WEB}:_phone_site", f"{_NEW_DEVICE_PAGE}:_phone_site"),
    "_split_ids": (f"{_WEB}:_split_ids", f"{_NEW_SCREEN}:_split_ids"),
    "erp_construction_dashboard": (f"{_WEB}:erp_construction_dashboard", f"{_NEW_PAGE}:erp_construction_dashboard"),
}

#: 바꿔치기할 자리. 만든 모듈이 아니라 그 이름을 읽어 쓰는 모듈을 적는다.
_PATCHES = {
    "build_file_view_url": (f"{_DISPLAY}:build_file_view_url", f"{_NEW_PREVIEW_ITEMS}:file_view_url"),
    "build_measurement_manager_phone_map": (
        f"{_DISPLAY}:build_measurement_manager_phone_map",
        f"{_NEW_ROWS}:build_measurement_manager_phone_map",
    ),
    "build_dashboard_cache_key": (f"{_WEB}:build_dashboard_cache_key", f"{_NEW_COUNTS}:build_dashboard_cache_key"),
    "compute_construction_summary_blob": (f"{_WEB}:compute_construction_summary_blob", f"{_NEW_COUNTS}:compute_construction_summary_blob"),
    "CONSTRUCTION_DASHBOARD_PAGE_SIZE": (f"{_WEB}:CONSTRUCTION_DASHBOARD_PAGE_SIZE", f"{_NEW_LIST_PAGE}:CONSTRUCTION_DASHBOARD_PAGE_SIZE"),
    # 하루 줄 상한은 줄을 읽는 곳 · 첫 화면 · 날짜 없는 집 목록이 저마다 읽는다.
    "DAY_ROWS_CAP_READ": (f"{_TABLET}:DAY_ROWS_CAP", f"{_NEW_TABLET_DAYS}:DAY_ROWS_CAP"),
    "DAY_ROWS_CAP_FIRST": (f"{_TABLET}:DAY_ROWS_CAP", f"{_NEW_TABLET_FIRST}:DAY_ROWS_CAP"),
    "DAY_ROWS_CAP_UNDATED": (f"{_VIEW}:DAY_ROWS_CAP", f"{_NEW_TABLET_VIEW}:DAY_ROWS_CAP"),
    "DAY_ROWS_LIMIT": (f"{_PHONE}:DAY_ROWS_LIMIT", f"{_NEW_PHONE_HOME}:DAY_ROWS_LIMIT"),
}

_FILES = {
    # 화면 주소의 코드를 글자로 읽는 시험이 본다. 저장소 바탕에서 시작하는 경로다.
    # 옛 코드는 파일 하나이고, 새 코드는 하는 일마다 파일이 다르다.
    "PAGE_SOURCE": ("foms/web/construction/dashboard.py", "foms/areas/construction_home/service/screen.py"),
    "PAGE_SCOPE_SOURCE": ("foms/web/construction/dashboard.py", "foms/areas/construction_home/queries/list_scope.py"),
    "PAGE_DEVICE_SOURCE": ("foms/web/construction/dashboard.py", "foms/areas/construction_home/service/device_page.py"),
}

_TABLE = AreaPaths("construction_home", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
