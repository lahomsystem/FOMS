"""비고 묶음과 비고를 읽고 저장하고 지우는 주소."""

import logging

from flask import jsonify, request

from foms.areas.estimate_catalog.queries.settings import load_notes_categories, save_notes_categories
from foms.areas.estimate_catalog.routes.audit import _audit_catalog
from foms.core.auth import login_required

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


@login_required
def api_wdcalculator_get_notes_categories():
    categories = load_notes_categories()
    return jsonify({'success': True, 'categories': categories})


@login_required
def api_wdcalculator_save_notes_category():
    try:
        data = request.get_json()
        if not data or not data.get('name'):
            return jsonify({'success': False, 'message': '카테고리명을 입력해주세요.'})
        categories = load_notes_categories()
        category_id = data.get('id')
        if category_id:
            category = next((c for c in categories if c.get('id') == category_id), None)
            if not category:
                return jsonify({'success': False, 'message': '카테고리를 찾을 수 없습니다.'})
            category['name'] = data.get('name', '').strip()
            if 'options' in data and data['options'] is not None:
                category['options'] = data['options']
        else:
            category_data = {'name': data.get('name', '').strip(), 'options': data.get('options', [])}
            category_data['id'] = max([c.get('id', 0) for c in categories] + [0]) + 1
            categories.append(category_data)
        if save_notes_categories(categories):
            return_category = next((c for c in categories if c.get('id') == (category_id or category_data['id'])), None) if category_id else category_data
            if return_category:
                return jsonify({
                    'success': True, 'message': '비고 카테고리가 저장되었습니다.',
                    'category': {'id': return_category.get('id'), 'name': return_category.get('name'), 'options': (return_category.get('options') or [])[:]}
                })
            _audit_catalog("notes_category", False, item_id=category_id,
                           name=(category_data or {}).get('name'))
            return jsonify({'success': True, 'message': '비고 카테고리가 저장되었습니다.'})
        return jsonify({'success': False, 'message': '비고 카테고리 저장에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_delete_notes_category(category_id):
    try:
        categories = [c for c in load_notes_categories() if c.get('id') != category_id]
        if save_notes_categories(categories):
            _audit_catalog("notes_category", True, item_id=category_id)
            return jsonify({'success': True, 'message': '비고 카테고리가 삭제되었습니다.'})
        return jsonify({'success': False, 'message': '비고 카테고리 삭제에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_save_notes_option(category_id):
    try:
        data = request.get_json()
        if not data or not data.get('name'):
            return jsonify({'success': False, 'message': '옵션명을 입력해주세요.'})
        categories = load_notes_categories()
        category = next((c for c in categories if c.get('id') == category_id), None)
        if not category:
            return jsonify({'success': False, 'message': '카테고리를 찾을 수 없습니다.'})
        option_data = {'name': data.get('name', '').strip(), 'price': 0}
        option_id = data.get('id')
        if option_id:
            option = next((o for o in category.get('options', []) if o.get('id') == option_id), None)
            if not option:
                return jsonify({'success': False, 'message': '옵션을 찾을 수 없습니다.'})
            option.update(option_data)
        else:
            category.setdefault('options', [])
            existing_ids = [o.get('id') for o in category['options'] if o and o.get('id') is not None]
            option_data['id'] = max(existing_ids + [0]) + 1
            category['options'].append(option_data)
        if save_notes_categories(categories):
            _audit_catalog("notes_option", False, item_id=(option_data or {}).get('id'),
                           name=(option_data or {}).get('name'))
            return jsonify({'success': True, 'message': '비고 옵션이 저장되었습니다.', 'option': option_data})
        return jsonify({'success': False, 'message': '비고 옵션 저장에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_delete_notes_option(category_id, option_id):
    try:
        categories = load_notes_categories()
        category = next((c for c in categories if c.get('id') == category_id), None)
        if not category:
            return jsonify({'success': False, 'message': '카테고리를 찾을 수 없습니다.'})
        original = category.get('options', [])
        for opt in original:
            if opt and opt.get('id') is None:
                existing_ids = [o.get('id') for o in original if o and o.get('id') is not None]
                opt['id'] = max(existing_ids + [0]) + 1
        remaining = []
        found = False
        for opt in original:
            if not opt:
                continue
            oid = opt.get('id')
            if oid is not None and int(oid) == option_id:
                found = True
                continue
            remaining.append(opt)
        if not found and 0 <= option_id < len(original):
            remaining = [o for i, o in enumerate(original) if i != option_id]
        elif not found:
            return jsonify({'success': False, 'message': f'삭제할 옵션을 찾을 수 없습니다. (option_id: {option_id})'})
        category['options'] = remaining
        if save_notes_categories(categories):
            _audit_catalog("notes_option", True, item_id=option_id)
            return jsonify({'success': True, 'message': '비고 옵션이 삭제되었습니다.'})
        return jsonify({'success': False, 'message': '비고 옵션 삭제에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_notes_categories": api_wdcalculator_get_notes_categories,
    "wdcalculator.api_wdcalculator_save_notes_category": api_wdcalculator_save_notes_category,
    "wdcalculator.api_wdcalculator_delete_notes_category": api_wdcalculator_delete_notes_category,
    "wdcalculator.api_wdcalculator_save_notes_option": api_wdcalculator_save_notes_option,
    "wdcalculator.api_wdcalculator_delete_notes_option": api_wdcalculator_delete_notes_option,
}
