"""AS 추천 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE = {
    "RULE_VERSION": (
        "foms.api.shipment.recommendations:RULE_VERSION",
        "foms.areas.ship_recommend.service.targets:RULE_VERSION",
    ),
    "SHREC_SOURCE": (
        "foms.api.shipment.recommendations:SHREC_SOURCE",
        "foms.areas.ship_recommend.service.targets:SHREC_SOURCE",
    ),
    "_build_linked_schedules_for_targets": (
        "foms.api.shipment.recommendations:_build_linked_schedules_for_targets",
        "foms.areas.ship_recommend.service.linked:_build_linked_schedules_for_targets",
    ),
    "_build_targets_for_order_ids": (
        "foms.api.shipment.recommendations:_build_targets_for_order_ids",
        "foms.areas.ship_recommend.service.targets:_build_targets_for_order_ids",
    ),
    "render_template": (
        "foms.api.shipment.recommendations:render_template",
        "foms.areas.ship_recommend.routes.recommend:render_template",
    ),
    "load_construction_nearby_valid_items": (
        "foms.services.schedule_recommendations:load_construction_nearby_valid_items",
        "foms.areas.ship_recommend.service.nearby_items:load_construction_nearby_valid_items",
    ),
    "recommend_nearby_schedules_for_targets": (
        "foms.services.schedule_recommendations:recommend_nearby_schedules_for_targets",
        "foms.areas.ship_recommend.service.nearby_targets:recommend_nearby_schedules_for_targets",
    ),
    "ASRecommendationError": (
        "foms.services.shipment.as_recommendation:ASRecommendationError",
        "foms.areas.ship_recommend.service.as_link:ASRecommendationError",
    ),
    "apply_as_recommendation": (
        "foms.services.shipment.as_recommendation:apply_as_recommendation",
        "foms.areas.ship_recommend.service.as_link:apply_as_recommendation",
    ),
    "cancel_as_recommendation": (
        "foms.services.shipment.as_recommendation:cancel_as_recommendation",
        "foms.areas.ship_recommend.service.as_link:cancel_as_recommendation",
    ),
    "_notify_as_installers": (
        "foms.services.shipment.as_recommendation_commit:_notify_as_installers",
        "foms.areas.ship_recommend.service.as_link_commit:_notify_as_installers",
    ),
}

#: 바꿔치기할 때는 이름을 만든 모듈이 아니라 읽어 쓰는 모듈을 적는다.
_PATCHES: dict[str, tuple[str, str]] = {
    "_build_linked_schedules_for_targets": (
        "foms.api.shipment.recommendations:_build_linked_schedules_for_targets",
        "foms.areas.ship_recommend.service.targets:_build_linked_schedules_for_targets",
    ),
    "get_cached_target": (
        "foms.api.shipment.recommendations:get_cached_target",
        "foms.areas.ship_recommend.service.targets:get_cached_target",
    ),
    "get_or_compute_candidate_pool": (
        "foms.api.shipment.recommendations:get_or_compute_candidate_pool",
        "foms.areas.ship_recommend.service.targets:get_or_compute_candidate_pool",
    ),
    "recommend_nearby_schedules_for_targets": (
        "foms.api.shipment.recommendations:recommend_nearby_schedules_for_targets",
        "foms.areas.ship_recommend.service.targets:recommend_nearby_schedules_for_targets",
    ),
    "set_cached_target": (
        "foms.api.shipment.recommendations:set_cached_target",
        "foms.areas.ship_recommend.service.targets:set_cached_target",
    ),
    "_compute_recommendation_payload": (
        "foms.api.shipment.recommendations:_compute_recommendation_payload",
        "foms.areas.ship_recommend.routes.recommend:_compute_recommendation_payload",
    ),
    "render_template": (
        "foms.api.shipment.recommendations:render_template",
        "foms.areas.ship_recommend.routes.recommend:render_template",
    ),
}

_FILES = {
    "TIMELINE_TEMPLATE": ("shipment/partials/asrec_timeline_partial.html", "ship_recommend/asrec_timeline.html"),
}

_TABLE = AreaPaths("ship_recommend", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
