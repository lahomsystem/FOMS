"""규격 칸에 미리 넣어 둔 값을 읽고 저장하고 지우는 주소."""
from __future__ import annotations

from flask import Response, jsonify, request

from foms.areas.estimate_catalog.queries.settings import (
    load_spec_field_presets,
    lock_catalog,
    save_spec_field_presets,
)
from foms.areas.estimate_catalog.routes.answers import catalog_change, record_change, refused, saved
from foms.areas.estimate_catalog.service.save_presets import known_field, put_preset, replace_presets
from foms.core.auth import login_required

_SAVED = "프리셋이 저장되었습니다."
_NOT_SAVED = "프리셋 저장에 실패했습니다."


@login_required
def api_wdcalculator_get_spec_field_presets() -> Response:
    """모든 규격 값. 주문 화면도 부른다."""
    return jsonify({"success": True, "spec_field_presets": load_spec_field_presets()})


@login_required
@catalog_change
def api_wdcalculator_save_spec_field_preset() -> Response:
    """`values` 목록을 보내면 그 칸을 통째로 바꾸고, 아니면 값 하나를 고치거나 더한다."""
    sent = request.get_json() or {}
    lock_catalog()
    field, presets = known_field(sent.get("field")), load_spec_field_presets()
    if isinstance(sent.get("values"), list):
        replace_presets(presets, field, sent["values"])
        if not save_spec_field_presets(presets):
            return refused(_NOT_SAVED)
        record_change("spec_field_preset", name=f"{field} 일괄 저장")
        return saved(_SAVED, spec_field_presets=load_spec_field_presets())
    name = put_preset(presets, field, sent)
    if not save_spec_field_presets(presets):
        return refused(_NOT_SAVED)
    record_change("spec_field_preset", item_id=sent.get("id"), name=name)
    rows = load_spec_field_presets()[field]
    preset = next((row for row in rows if row["name"] == name), None)
    return saved(_SAVED, preset=preset, spec_field_presets={field: rows})


@login_required
@catalog_change
def api_wdcalculator_delete_spec_field_preset(field: str, preset_id: int) -> Response:
    """값 하나를 지운다."""
    lock_catalog()
    name, presets = known_field(field), load_spec_field_presets()
    presets[name] = [row for row in presets[name] if row["id"] != preset_id]
    if not save_spec_field_presets(presets):
        return refused("프리셋 삭제에 실패했습니다.")
    record_change("spec_field_preset", deleted=True, item_id=preset_id)
    return saved("프리셋이 삭제되었습니다.")


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_spec_field_presets": api_wdcalculator_get_spec_field_presets,
    "wdcalculator.api_wdcalculator_save_spec_field_preset": api_wdcalculator_save_spec_field_preset,
    "wdcalculator.api_wdcalculator_delete_spec_field_preset": api_wdcalculator_delete_spec_field_preset,
}
