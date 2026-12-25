"""도면 마법사 구역 시험이 부르거나 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.drawing_wizard"
_NEW = "foms.areas.drawing_wizard"
_OLD_PAGE = "foms.web.drawing.wizard"
_NEW_PAGE = f"{_NEW}.service.page"


def _same_names(old: str, new: str, *names: str) -> dict[str, tuple[str, str]]:
    """이름은 그대로이고 모듈만 바뀐 것들."""
    return {name: (f"{old}:{name}", f"{new}:{name}") for name in names}


_CODE = {
    "part_memory": (f"{_OLD}_part_memory", f"{_NEW}.service.part_memory"),
    **_same_names(f"{_OLD}_defaults", f"{_NEW}.service.defaults",
                  "build_wizard_defaults", "resolve_assignee_drew_en", "_resolve_logo"),
    **_same_names(f"{_OLD}_bom_rules", f"{_NEW}.service.bom_rules",
                  "BOM_RULES_KEY", "DEFAULT_RULES", "BomRulesConflictError", "BomRulesPreconditionError",
                  "BomRulesSchemaError", "load_bom_rules", "update_bom_rules", "validate_bom_rules"),
    **_same_names(f"{_OLD}_presets", f"{_NEW}.queries.presets", "DRAWING_WIZARD_PRESETS_KEY", "WIZ_PRESET_POLICY_ID"),
    **_same_names(f"{_OLD}_presets", f"{_NEW}.service.presets",
                  "MAX_LABEL_LEN", "MAX_PRESETS", "MAX_TEXT_LEN", "PresetUpdateResult", "WizardPresetConflictError",
                  "WizardPresetIdempotencyConflictError", "WizardPresetPreconditionError", "WizardPresetSchemaError",
                  "sanitize_wizard_presets", "update_wizard_presets", "validate_wizard_presets"),
    **_same_names(_OLD_PAGE, _NEW_PAGE, "_save_send_config"),
}

_PATCHES = {
    **_same_names(f"{_OLD}_defaults", f"{_NEW}.service.defaults", "load_erp_shipment_settings", "partner_logo_mode"),
    # 옛 코드는 부를 때마다 원래 모듈에서 가져오고, 새 코드는 처음에 한 번 가져온다.
    "resolve_manager_phone_for_queue": ("foms.services.erp_mobile_order_display:resolve_manager_phone_for_queue",
                                        f"{_NEW}.service.defaults:resolve_manager_phone_for_queue"),
    **_same_names(_OLD_PAGE, _NEW_PAGE, "can_send_drawing", "is_drawing_hotfix_stage"),
}

_TABLE = AreaPaths("drawing_wizard", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
