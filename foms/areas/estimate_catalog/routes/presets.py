"""규격 칸에 미리 넣어 둔 값을 읽고 저장하고 지우는 주소."""

import logging

from flask import jsonify, request

from foms.areas.estimate_catalog.queries.settings import load_spec_field_presets, save_spec_field_presets
from foms.areas.estimate_catalog.routes.audit import _audit_catalog
from foms.areas.estimate_catalog.schemas.catalog import SPEC_PRESET_FIELDS
from foms.core.auth import login_required

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


@login_required
def api_wdcalculator_get_spec_field_presets():
    """ERP 스펙 필드(색상/손잡이/내부/기타) 드롭다운 프리셋 전체 조회"""
    return jsonify({'success': True, 'spec_field_presets': load_spec_field_presets()})


@login_required
def api_wdcalculator_save_spec_field_preset():
    """ERP 스펙 필드 프리셋 저장.

    - ``{field, values:[...]}``: 해당 필드 프리셋 전체 교체
    - ``{field, name, id?}``: 단건 추가(또는 id 지정 시 수정)
    """
    try:
        data = request.get_json() or {}
        field = (data.get('field') or '').strip()
        if field not in SPEC_PRESET_FIELDS:
            return jsonify({'success': False, 'message': '지원하지 않는 스펙 필드입니다.'})
        presets = load_spec_field_presets()
        # 전체 교체 모드
        if isinstance(data.get('values'), list):
            presets[field] = [{'name': str(v or '').strip()} for v in data['values']]
            if save_spec_field_presets(presets):
                _audit_catalog("spec_field_preset", False, name=f"{field} 일괄 저장")
                return jsonify({
                    'success': True, 'message': '프리셋이 저장되었습니다.',
                    'spec_field_presets': load_spec_field_presets(),
                })
            return jsonify({'success': False, 'message': '프리셋 저장에 실패했습니다.'})
        # 단건 추가/수정 모드
        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'success': False, 'message': '값을 입력해주세요.'})
        field_items = presets.get(field, [])
        preset_id = data.get('id')
        if preset_id:
            target = next((p for p in field_items if p.get('id') == preset_id), None)
            if not target:
                return jsonify({'success': False, 'message': '프리셋을 찾을 수 없습니다.'})
            target['name'] = name
        else:
            existing_ids = [p.get('id') for p in field_items if p.get('id') is not None]
            field_items.append({'id': max(existing_ids + [0]) + 1, 'name': name})
            presets[field] = field_items
        if save_spec_field_presets(presets):
            _audit_catalog("spec_field_preset", False, item_id=preset_id, name=name)
            saved_field = load_spec_field_presets().get(field, [])
            saved = next((p for p in saved_field if p.get('name') == name), None)
            return jsonify({
                'success': True, 'message': '프리셋이 저장되었습니다.',
                'preset': saved, 'spec_field_presets': {field: saved_field},
            })
        return jsonify({'success': False, 'message': '프리셋 저장에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_delete_spec_field_preset(field, preset_id):
    """ERP 스펙 필드 프리셋 단건 삭제"""
    try:
        field = (field or '').strip()
        if field not in SPEC_PRESET_FIELDS:
            return jsonify({'success': False, 'message': '지원하지 않는 스펙 필드입니다.'})
        presets = load_spec_field_presets()
        presets[field] = [p for p in presets.get(field, []) if p.get('id') != preset_id]
        if save_spec_field_presets(presets):
            _audit_catalog("spec_field_preset", True, item_id=preset_id)
            return jsonify({'success': True, 'message': '프리셋이 삭제되었습니다.'})
        return jsonify({'success': False, 'message': '프리셋 삭제에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_spec_field_presets": api_wdcalculator_get_spec_field_presets,
    "wdcalculator.api_wdcalculator_save_spec_field_preset": api_wdcalculator_save_spec_field_preset,
    "wdcalculator.api_wdcalculator_delete_spec_field_preset": api_wdcalculator_delete_spec_field_preset,
}
