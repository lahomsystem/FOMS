"""출고 배정 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE = {
    "api_erp_shipment_update": (
        "foms.api.shipment.settings:api_erp_shipment_update",
        "foms.areas.ship_assign.routes.update:api_erp_shipment_update",
    ),
    "active_worker_ids": (
        "foms.services.crew.assignments:active_worker_ids",
        "foms.areas.ship_assign.service.crew_assignments:active_worker_ids",
    ),
    "assign_worker": (
        "foms.services.crew.assignments:assign_worker",
        "foms.areas.ship_assign.service.crew_assignments:assign_worker",
    ),
    "day_places_refs": (
        "foms.services.shipment.day_load:day_places_refs",
        "foms.areas.ship_assign.service.load_view:day_places_refs",
    ),
    "day_summary": (
        "foms.services.shipment.day_load:day_summary",
        "foms.areas.ship_assign.service.load_view:day_summary",
    ),
    "LOAD_BOTH": ("foms.services.shipment.item_load:LOAD_BOTH", "foms.areas.ship_assign.service.item_load:LOAD_BOTH"),
    "UnknownItemError": (
        "foms.services.shipment.item_load:UnknownItemError",
        "foms.areas.ship_assign.service.item_load:UnknownItemError",
    ),
    "apply_item_load": (
        "foms.services.shipment.item_load:apply_item_load",
        "foms.areas.ship_assign.service.item_load:apply_item_load",
    ),
    "day_load_summary": (
        "foms.services.shipment.item_load:day_load_summary",
        "foms.areas.ship_assign.service.item_load:day_load_summary",
    ),
    "item_load_lines": (
        "foms.services.shipment.item_load:item_load_lines",
        "foms.areas.ship_assign.service.item_load:item_load_lines",
    ),
    "load_chain_age_seconds": (
        "foms.services.shipment.item_load:load_chain_age_seconds",
        "foms.areas.ship_assign.service.item_load:load_chain_age_seconds",
    ),
    "load_chain_moves": (
        "foms.services.shipment.item_load:load_chain_moves",
        "foms.areas.ship_assign.service.item_load:load_chain_moves",
    ),
    "load_places": (
        "foms.services.shipment.item_load:load_places",
        "foms.areas.ship_assign.service.item_load:load_places",
    ),
    "places_of_load": (
        "foms.services.shipment.item_load:places_of_load",
        "foms.areas.ship_assign.service.item_load:places_of_load",
    ),
    "resolve_item_load": (
        "foms.services.shipment.item_load:resolve_item_load",
        "foms.areas.ship_assign.service.item_load:resolve_item_load",
    ),
    "today_load_plan": (
        "foms.services.shipment.item_load:today_load_plan",
        "foms.areas.ship_assign.service.item_load:today_load_plan",
    ),
    "apply_order_workers": (
        "foms.services.shipment.item_workers:apply_order_workers",
        "foms.areas.ship_assign.service.item_workers:apply_order_workers",
    ),
    "day_item_names": (
        "foms.services.shipment.item_workers:day_item_names",
        "foms.areas.ship_assign.service.item_workers:day_item_names",
    ),
    "has_empty_item": (
        "foms.services.shipment.item_workers:has_empty_item",
        "foms.areas.ship_assign.service.item_workers:has_empty_item",
    ),
    "item_shares": (
        "foms.services.shipment.item_workers:item_shares",
        "foms.areas.ship_assign.service.item_workers:item_shares",
    ),
    "item_workers_view": (
        "foms.services.shipment.item_workers:item_workers_view",
        "foms.areas.ship_assign.service.item_workers:item_workers_view",
    ),
    "mixed_lists": (
        "foms.services.shipment.item_workers:mixed_lists",
        "foms.areas.ship_assign.service.item_workers:mixed_lists",
    ),
    "norm_name": (
        "foms.services.shipment.item_workers:norm_name",
        "foms.areas.ship_assign.service.item_workers:norm_name",
    ),
    "normalize_item_workers": (
        "foms.services.shipment.item_workers:normalize_item_workers",
        "foms.areas.ship_assign.service.item_workers:normalize_item_workers",
    ),
    "outsource_refs": (
        "foms.services.shipment.item_workers:outsource_refs",
        "foms.areas.ship_assign.service.item_workers:outsource_refs",
    ),
    "ref_aliases": (
        "foms.services.shipment.item_workers:ref_aliases",
        "foms.areas.ship_assign.service.item_workers:ref_aliases",
    ),
    "row_names": (
        "foms.services.shipment.item_workers:row_names",
        "foms.areas.ship_assign.service.item_workers:row_names",
    ),
    "set_item_workers": (
        "foms.services.shipment.item_workers:set_item_workers",
        "foms.areas.ship_assign.service.item_workers:set_item_workers",
    ),
    "split_outsource": (
        "foms.services.shipment.item_workers:split_outsource",
        "foms.areas.ship_assign.service.item_workers:split_outsource",
    ),
    "load_split_by_item": (
        "foms.services.shipment.load_line:load_split_by_item",
        "foms.areas.ship_assign.service.load_view:load_split_by_item",
    ),
    "MAIN_INSTALLERS_KEY": (
        "foms.services.shipment.main_installers:MAIN_INSTALLERS_KEY",
        "foms.areas.ship_assign.service.main_installers:MAIN_INSTALLERS_KEY",
    ),
    "MAIN_ITEM_WORKERS_KEY": (
        "foms.services.shipment.main_installers:MAIN_ITEM_WORKERS_KEY",
        "foms.areas.ship_assign.service.main_installers:MAIN_ITEM_WORKERS_KEY",
    ),
    "MAIN_UNTIL_KEY": (
        "foms.services.shipment.main_installers:MAIN_UNTIL_KEY",
        "foms.areas.ship_assign.service.main_installers:MAIN_UNTIL_KEY",
    ),
    "forget_main": (
        "foms.services.shipment.main_installers:forget_main",
        "foms.areas.ship_assign.service.main_installers:forget_main",
    ),
    "has_main": (
        "foms.services.shipment.main_installers:has_main",
        "foms.areas.ship_assign.service.main_installers:has_main",
    ),
    "keep_main_on_change": (
        "foms.services.shipment.main_installers:keep_main_on_change",
        "foms.areas.ship_assign.service.main_installers:keep_main_on_change",
    ),
    "main_applies": (
        "foms.services.shipment.main_installers:main_applies",
        "foms.areas.ship_assign.service.main_installers:main_applies",
    ),
    "main_names": (
        "foms.services.shipment.main_installers:main_names",
        "foms.areas.ship_assign.service.main_installers:main_names",
    ),
    "main_view": (
        "foms.services.shipment.main_installers:main_view",
        "foms.areas.ship_assign.service.main_installers:main_view",
    ),
    "related_names": (
        "foms.services.shipment.main_installers:related_names",
        "foms.areas.ship_assign.service.main_installers:related_names",
    ),
    "remember_main": (
        "foms.services.shipment.main_installers:remember_main",
        "foms.areas.ship_assign.service.main_installers:remember_main",
    ),
    "construction_counts_ours": (
        "foms.services.shipment.separate_day_counts:construction_counts_ours",
        "foms.areas.ship_assign.service.separate_days:construction_counts_ours",
    ),
    "KIND_LABELS": (
        "foms.services.shipment.separate_install:KIND_LABELS",
        "foms.areas.ship_assign.service.separate_install:KIND_LABELS",
    ),
    "SEPARATE_KIND_LOAD": (
        "foms.services.shipment.separate_install:SEPARATE_KIND_LOAD",
        "foms.areas.ship_assign.service.separate_install:SEPARATE_KIND_LOAD",
    ),
    "SeparateView": (
        "foms.services.shipment.separate_install:SeparateView",
        "foms.areas.ship_assign.service.separate_install:SeparateView",
    ),
    "as_row_view": (
        "foms.services.shipment.separate_install:as_row_view",
        "foms.areas.ship_assign.service.separate_install:as_row_view",
    ),
    "judge": (
        "foms.services.shipment.separate_install:judge",
        "foms.areas.ship_assign.service.separate_install:judge",
    ),
    "judge_order": (
        "foms.services.shipment.separate_install:judge_order",
        "foms.areas.ship_assign.service.separate_install:judge_order",
    ),
    "judge_order_span": (
        "foms.services.shipment.separate_install:judge_order_span",
        "foms.areas.ship_assign.service.separate_install:judge_order_span",
    ),
    "known_names": (
        "foms.services.shipment.separate_install:known_names",
        "foms.areas.ship_assign.service.separate_install:known_names",
    ),
    "load_mark_text": (
        "foms.services.shipment.separate_install:load_mark_text",
        "foms.areas.ship_assign.service.separate_install:load_mark_text",
    ),
    "separate_map": (
        "foms.services.shipment.separate_install:separate_map",
        "foms.areas.ship_assign.service.separate_install:separate_map",
    ),
    "ALLOWED_SETTINGS_KEYS": (
        "foms.services.shipment.writer:ALLOWED_SETTINGS_KEYS",
        "foms.areas.ship_assign.service.writer:ALLOWED_SETTINGS_KEYS",
    ),
    "CONSTRUCTION_WORKERS_MAX": (
        "foms.services.shipment.writer:CONSTRUCTION_WORKERS_MAX",
        "foms.areas.ship_assign.service.writer:CONSTRUCTION_WORKERS_MAX",
    ),
    "DEFAULT_SITE_EXTRA_COLOR": (
        "foms.services.shipment.writer:DEFAULT_SITE_EXTRA_COLOR",
        "foms.areas.ship_assign.service.writer:DEFAULT_SITE_EXTRA_COLOR",
    ),
    "SETTINGS_STRING_MAX": (
        "foms.services.shipment.writer:SETTINGS_STRING_MAX",
        "foms.areas.ship_assign.service.writer:SETTINGS_STRING_MAX",
    ),
    "SITE_EXTRA_COLORS": (
        "foms.services.shipment.writer:SITE_EXTRA_COLORS",
        "foms.areas.ship_assign.service.writer:SITE_EXTRA_COLORS",
    ),
    "SITE_EXTRA_MAX": (
        "foms.services.shipment.writer:SITE_EXTRA_MAX",
        "foms.areas.ship_assign.service.writer:SITE_EXTRA_MAX",
    ),
    "apply_shipment_settings": (
        "foms.services.shipment.writer:apply_shipment_settings",
        "foms.areas.ship_assign.service.writer:apply_shipment_settings",
    ),
    "build_shipment_settings_patch": (
        "foms.services.shipment.writer:build_shipment_settings_patch",
        "foms.areas.ship_assign.service.writer:build_shipment_settings_patch",
    ),
    "normalize_item_workers_payload": (
        "foms.services.shipment.writer:normalize_item_workers_payload",
        "foms.areas.ship_assign.service.writer:normalize_item_workers_payload",
    ),
    "build_shipment_change_banner": (
        "foms.services.shipment_change_alerts:build_shipment_change_banner",
        "foms.areas.ship_assign.service.change_alerts:build_shipment_change_banner",
    ),
    "collect_shipment_change_alerts": (
        "foms.services.shipment_change_alerts:collect_shipment_change_alerts",
        "foms.areas.ship_assign.service.change_alerts:collect_shipment_change_alerts",
    ),
    "compute_shipment_ack_window": (
        "foms.services.shipment_change_alerts:compute_shipment_ack_window",
        "foms.areas.ship_assign.service.change_alerts:compute_shipment_ack_window",
    ),
    "AS_SHIPMENT_STATUSES": (
        "foms.services.shipment_dashboard_helpers:AS_SHIPMENT_STATUSES",
        "foms.areas.ship_assign.service.order_days:AS_SHIPMENT_STATUSES",
    ),
    "_normalize_worker_name": (
        "foms.services.shipment_dashboard_helpers:_normalize_worker_name",
        "foms.areas.ship_assign.service.order_days:_normalize_worker_name",
    ),
    "extract_all_construction_dates": (
        "foms.services.shipment_dashboard_helpers:extract_all_construction_dates",
        "foms.areas.ship_assign.service.order_days:extract_all_construction_dates",
    ),
    "extract_dashboard_target_dates": (
        "foms.services.shipment_dashboard_helpers:extract_dashboard_target_dates",
        "foms.areas.ship_assign.service.order_days:extract_dashboard_target_dates",
    ),
    "order_spec_units": (
        "foms.services.shipment_dashboard_helpers:order_spec_units",
        "foms.areas.ship_assign.service.order_days:order_spec_units",
    ),
    "shipment_as_visit_condition": (
        "foms.services.shipment_dashboard_helpers:shipment_as_visit_condition",
        "foms.areas.ship_assign.service.order_days:shipment_as_visit_condition",
    ),
    "visible_items_for_dates": (
        "foms.services.shipment_dashboard_helpers:visible_items_for_dates",
        "foms.areas.ship_assign.service.order_days:visible_items_for_dates",
    ),
    "visible_spec_units": (
        "foms.services.shipment_dashboard_helpers:visible_spec_units",
        "foms.areas.ship_assign.service.order_days:visible_spec_units",
    ),
}

#: 바꿔치기할 때는 이름을 만든 모듈이 아니라 읽어 쓰는 모듈을 적는다.
_PATCHES: dict[str, tuple[str, str]] = {
    "_invalidate_shipment_after_workers": (
        "foms.api.shipment.settings:_invalidate_shipment_after_workers",
        "foms.areas.ship_assign.service.after_save:_invalidate_shipment_after_workers",
    ),
    "is_list_freelancer": (
        "foms.api.shipment.settings:is_list_freelancer",
        "foms.areas.ship_assign.service.save_request:is_list_freelancer",
    ),
}

_TABLE = AreaPaths("ship_assign", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
