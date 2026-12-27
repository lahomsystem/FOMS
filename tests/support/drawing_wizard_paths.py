"""도면 마법사 구역 시험이 부르거나 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import re
from types import ModuleType
from typing import Any

from tests.support.area_paths import ROOT, AreaPaths

_OLD = "foms.services.drawing_wizard"
_NEW = "foms.areas.drawing_wizard"
_OLD_API = "foms.api.drawing.wizard"
_OLD_PAGE = "foms.web.drawing.wizard"
_NEW_PAGE = f"{_NEW}.service.page"
_OLD_API = "foms.api.drawing.wizard"


def _same_names(old: str, new: str, *names: str) -> dict[str, tuple[str, str]]:
    """이름은 그대로이고 모듈만 바뀐 것들."""
    return {name: (f"{old}:{name}", f"{new}:{name}") for name in names}


def _open_names(old: str, new: str, *names: str) -> dict[str, tuple[str, str]]:
    """새 코드에서 밑줄을 뗀 것들. 시험은 옛 이름으로 부른다."""
    return {name: (f"{old}:{name}", f"{new}:{name.lstrip('_')}") for name in names}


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
    **_open_names(_OLD_PAGE, _NEW_PAGE, "_save_send_config"),
    **_open_names(_OLD_API, f"{_NEW}.service.state", "_build_products", "_load_structured_data"),
    **_same_names(_OLD_API, f"{_NEW}.service.state", "_project_wizard_state"),
    **_open_names(_OLD_API, f"{_NEW}.service.validate", "_PART_LABELS"),
    **_same_names(_OLD_API, f"{_NEW}.service.validate", "_validate_part"),
    **_same_names(_OLD_API, f"{_NEW}.service.validate_calc", "_CALC_CHOICES", "_CALC_MOD_NUMBERS", "_CALC_NUMBERS",
                  "_MAX_REVIEW_KEYS", "_REVIEW_KEY_RE"),
    **_open_names(_OLD_API, f"{_NEW}.service.validate_calc", "_validate_calc", "_validate_review"),
    **_open_names(_OLD_API, f"{_NEW}.queries.state", "_build_measure_photos"),
}

_PATCHES = {
    **_same_names(f"{_OLD}_defaults", f"{_NEW}.service.defaults", "load_erp_shipment_settings", "partner_logo_mode"),
    # 옛 코드는 부를 때마다 원래 모듈에서 가져오고, 새 코드는 처음에 한 번 가져온다.
    "resolve_manager_phone_for_queue": ("foms.services.erp_mobile_order_display:resolve_manager_phone_for_queue",
                                        f"{_NEW}.service.defaults:resolve_manager_phone_for_queue"),
    **_same_names(_OLD_PAGE, _NEW_PAGE, "can_send_drawing", "is_drawing_hotfix_stage"),
    # 옛 코드는 한 파일에서, 새 코드는 세 파일에서 저장소를 부른다. 셋을 함께 바꿔야 한다.
    "assets_storage": (f"{_OLD_API}:get_storage", f"{_NEW}.routes.assets:get_storage"),
    "pending_storage": (f"{_OLD_API}:get_storage", f"{_NEW}.routes.pending:get_storage"),
    "versions_storage": (f"{_OLD_API}:get_storage", f"{_NEW}.service.pending_versions:get_storage"),
    "lock_order_row": (f"{_OLD_API}:lock_order_row", f"{_NEW}.service.common:lock_order_row"),
    # 저장해도 되는 사람인지도 옛 코드는 한 파일에서, 새 코드는 네 파일에서 묻는다.
    **{f"{name}_can_save": (f"{_OLD_API}:_can_save_wizard", f"{_NEW}.routes.{name}:can_save_wizard")
       for name in ("assets", "pending", "presets", "state")},
}

_OLD_CSS = "static/css/contexts/drawing"
_NEW_CSS = "frontend/drawing_wizard/css"
_FILES = {
    "wizard.css": (f"{_OLD_CSS}/wizard.css", f"{_NEW_CSS}/wizard.css"),
    "wizard-v2.css": (f"{_OLD_CSS}/wizard-v2.css", f"{_NEW_CSS}/wizard-v2.css"),
    # 상세 화면도 함께 쓰는 모양이라 새 자리는 바탕 구역에 있다.
    "sheet-factory.css": (f"{_OLD_CSS}/sheet-factory.css", "frontend/drawing_base/css/sheet-factory.css"),
}

_TABLE = AreaPaths("drawing_wizard", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def css_text(name: str) -> str:
    """CSS 파일의 글자를 준다. 새 파일이 ``@import`` 로 부르는 파일은 적힌 차례대로 펼친다."""
    path = ROOT / _TABLE.get(name)
    return re.sub(
        r"^@import ['\"](.+?)['\"];\n",
        lambda found: (path.parent / found.group(1)).read_text(encoding="utf-8"),
        path.read_text(encoding="utf-8"),
        flags=re.M,
    )


def patch_storage(patch: Any, get_storage: Any) -> None:
    """저장소를 부르는 자리를 모두 ``get_storage`` 로 바꾼다."""
    for name in ("assets_storage", "pending_storage", "versions_storage"):
        patch.setattr(*patch_target(name), get_storage)


def patch_can_save(patch: Any, can_save: Any) -> None:
    """저장해도 되는 사람인지 묻는 자리를 모두 ``can_save`` 로 바꾼다."""
    for name in ("assets", "pending", "presets", "state"):
        patch.setattr(*patch_target(f"{name}_can_save"), can_save)
