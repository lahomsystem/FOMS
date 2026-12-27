"""출고 설정 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE = {
    "erp_shipment_settings": (
        "foms.api.shipment.settings:erp_shipment_settings",
        "foms.areas.ship_setup.routes.settings:erp_shipment_settings",
    ),
    "ORDERER_LOGOS_KEY": (
        "foms.services.shipment.orderer_logos:ORDERER_LOGOS_KEY",
        "foms.areas.ship_setup.service.logos:ORDERER_LOGOS_KEY",
    ),
    "load_entries": (
        "foms.services.shipment.orderer_logos:load_entries",
        "foms.areas.ship_setup.service.logos:load_entries",
    ),
    "read_logo_image": (
        "foms.services.shipment.orderer_logos:read_logo_image",
        "foms.areas.ship_setup.service.logos:read_logo_image",
    ),
    "resolve_orderer_logo_id": (
        "foms.services.shipment.orderer_logos:resolve_orderer_logo_id",
        "foms.areas.ship_setup.service.logos:resolve_orderer_logo_id",
    ),
    "SEPARATE_OVERLAP_MESSAGE": (
        "foms.services.shipment_reference:SEPARATE_OVERLAP_MESSAGE",
        "foms.areas.ship_setup.schemas.reference:SEPARATE_OVERLAP_MESSAGE",
    ),
    "SHIPMENT_REFERENCE_POLICY_ID": (
        "foms.services.shipment_reference:SHIPMENT_REFERENCE_POLICY_ID",
        "foms.areas.ship_setup.schemas.reference:SHIPMENT_REFERENCE_POLICY_ID",
    ),
    "SHIPMENT_REFERENCE_SETTING_KEY": (
        "foms.services.shipment_reference:SHIPMENT_REFERENCE_SETTING_KEY",
        "foms.areas.ship_setup.schemas.reference:SHIPMENT_REFERENCE_SETTING_KEY",
    ),
    "ShipmentReferenceConflictError": (
        "foms.services.shipment_reference:ShipmentReferenceConflictError",
        "foms.areas.ship_setup.schemas.reference:ShipmentReferenceConflictError",
    ),
    "ShipmentReferenceDuplicateError": (
        "foms.services.shipment_reference:ShipmentReferenceDuplicateError",
        "foms.areas.ship_setup.schemas.reference:ShipmentReferenceDuplicateError",
    ),
    "ShipmentReferenceIdempotencyConflictError": (
        "foms.services.shipment_reference:ShipmentReferenceIdempotencyConflictError",
        "foms.areas.ship_setup.schemas.reference:ShipmentReferenceIdempotencyConflictError",
    ),
    "ShipmentReferencePreconditionError": (
        "foms.services.shipment_reference:ShipmentReferencePreconditionError",
        "foms.areas.ship_setup.schemas.reference:ShipmentReferencePreconditionError",
    ),
    "ShipmentReferenceSchemaError": (
        "foms.services.shipment_reference:ShipmentReferenceSchemaError",
        "foms.areas.ship_setup.schemas.reference:ShipmentReferenceSchemaError",
    ),
    "_validate_construction_workers": (
        "foms.services.shipment_reference:_validate_construction_workers",
        "foms.areas.ship_setup.service.reference_rules:_validate_construction_workers",
    ),
    "_validate_drawing_managers": (
        "foms.services.shipment_reference:_validate_drawing_managers",
        "foms.areas.ship_setup.service.reference_rules:_validate_drawing_managers",
    ),
    "backfill_drawing_managers_from_legacy": (
        "foms.services.shipment_reference:backfill_drawing_managers_from_legacy",
        "foms.areas.ship_setup.service.reference_rules:backfill_drawing_managers_from_legacy",
    ),
    "project_to_legacy_shape": (
        "foms.services.shipment_reference:project_to_legacy_shape",
        "foms.areas.ship_setup.service.reference_rules:project_to_legacy_shape",
    ),
    "update_shipment_reference_lists": (
        "foms.services.shipment_reference:update_shipment_reference_lists",
        "foms.areas.ship_setup.service.reference_save:update_shipment_reference_lists",
    ),
    "validate_reference_payload": (
        "foms.services.shipment_reference:validate_reference_payload",
        "foms.areas.ship_setup.service.reference_rules:validate_reference_payload",
    ),
}

#: 바꿔치기할 때는 이름을 만든 모듈이 아니라 읽어 쓰는 모듈을 적는다.
_PATCHES: dict[str, tuple[str, str]] = {
    "get_storage": ("foms.api.shipment.orderer_logos:get_storage", "foms.areas.ship_setup.routes.logos:get_storage"),
}

#: 화면이 싣는 파일. 옛 화면은 저장 스크립트를 템플릿 안에 적어 두어 파일이 따로 없다.
_FILES: dict[str, tuple[str, str]] = {
    "PAGE_HTML": ("shipment/settings.html", "ship_setup/page.html"),
    "LOGO_SCRIPT": ("js/shipment/orderer-logos.js", "dist/ship-setup.js"),
    "SCREEN_CSS": ("css/components/foms-shipment-worker-calendar.css", "dist/ship-setup.css"),
    "SAVE_SCRIPT": ("", "dist/ship-setup.js"),
    "READ_LISTS": ("", "frontend/ship_setup/read-lists.ts"),
}

_TABLE = AreaPaths("ship_setup", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
