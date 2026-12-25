"""추가 옵션 묶음과 옵션을 읽고 저장하고 지우는 주소."""

import logging

from flask import jsonify, request

from foms.areas.estimate_catalog.queries.settings import (
    load_additional_option_categories,
    save_additional_option_categories,
)
from foms.areas.estimate_catalog.routes.audit import _audit_catalog
from foms.areas.estimate_catalog.schemas.catalog import clean_categories_data
from foms.areas.estimate_catalog.service.display_order import sorted_categories
from foms.core.auth import login_required

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


@login_required
def api_wdcalculator_get_categories():
    categories = sorted_categories(load_additional_option_categories())  # 화면과 같은 차례
    return jsonify({'success': True, 'categories': categories})


@login_required
def api_wdcalculator_save_category():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '데이터가 없습니다.'})
        if not data.get('name'):
            return jsonify({'success': False, 'message': '카테고리명을 입력해주세요.'})
        categories = load_additional_option_categories()
        category_id = data.get('id')
        category_data = {'name': data.get('name', '').strip(), 'options': data.get('options', [])}
        if category_id:
            found = False
            for i, category in enumerate(categories):
                if category.get('id') == category_id:
                    category['name'] = category_data['name']
                    if 'options' in category_data and category_data['options'] is not None:
                        existing_options = category.get('options', [])
                        for new_option in category_data['options']:
                            if 'id' not in new_option or not new_option.get('id'):
                                option_ids = [o.get('id') or 0 for o in existing_options if o.get('id')]
                                new_option['id'] = max(option_ids, default=0) + 1
                                existing_options.append(new_option)
                        category['options'] = existing_options
                    found = True
                    break
            if not found:
                return jsonify({'success': False, 'message': '카테고리를 찾을 수 없습니다.'})
        else:
            existing_category = next((c for c in categories if c.get('name') == category_data['name']), None)
            if existing_category:
                if 'options' in category_data and category_data['options']:
                    existing_options = existing_category.get('options', [])
                    for new_option in category_data['options']:
                        if 'id' not in new_option or not new_option.get('id'):
                            option_ids = [o.get('id') or 0 for o in existing_options if o.get('id')]
                            new_option['id'] = max(option_ids, default=0) + 1
                            existing_options.append(new_option)
                    existing_category['options'] = existing_options
            else:
                new_id = max([c.get('id', 0) for c in categories], default=0) + 1
                category_data['id'] = new_id
                category_data.setdefault('options', [])
                for option in category_data['options']:
                    if 'id' not in option or not option.get('id'):
                        all_option_ids = []
                        for cat in categories:
                            if cat.get('options'):
                                all_option_ids.extend([o.get('id') or 0 for o in cat['options'] if o.get('id')])
                        all_option_ids.extend([o.get('id') or 0 for o in category_data['options'] if o.get('id')])
                        option['id'] = max(all_option_ids, default=0) + 1
                categories.append(category_data)
        cleaned = clean_categories_data(categories)
        if save_additional_option_categories(cleaned):
            _audit_catalog("category", False, item_id=category_id,
                           name=(category_data or {}).get('name'))
            if category_id:
                updated = next((c for c in cleaned if c.get('id') == category_id), None)
                if updated:
                    return jsonify({
                        'success': True, 'message': '카테고리가 저장되었습니다.',
                        'category': {'id': updated.get('id'), 'name': updated.get('name', ''), 'options': (updated.get('options') or [])[:]}
                    })
            return jsonify({'success': True, 'message': '카테고리가 저장되었습니다.'})
        return jsonify({'success': False, 'message': '카테고리 저장에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_delete_category(category_id):
    try:
        categories = [c for c in load_additional_option_categories() if c['id'] != category_id]
        if save_additional_option_categories(categories):
            _audit_catalog("category", True, item_id=category_id)
            return jsonify({'success': True, 'message': '카테고리가 삭제되었습니다.'})
        return jsonify({'success': False, 'message': '카테고리 삭제에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_save_option(category_id):
    try:
        data = request.get_json()
        if not data or not data.get('name'):
            return jsonify({'success': False, 'message': '옵션명을 입력해주세요.'})
        if data.get('price') is None:
            return jsonify({'success': False, 'message': '가격을 입력해주세요.'})
        categories = load_additional_option_categories()
        category = next((c for c in categories if c.get('id') == category_id), None)
        if not category:
            return jsonify({'success': False, 'message': '카테고리를 찾을 수 없습니다.'})
        option_data = {'name': data.get('name', '').strip(), 'price': int(float(data.get('price', 0)))}
        option_id = data.get('id')
        if option_id:
            found = False
            for i, option in enumerate(category.get('options', [])):
                if option.get('id') == option_id:
                    # 고쳐도 옵션 id 는 그대로 — 회사 지식 계산기 자리(calc:option/<카테고리>:<옵션>)가 id 로 가리킨다
                    category['options'][i] = {**option_data, 'id': option_id}
                    found = True
                    break
            if not found:
                return jsonify({'success': False, 'message': '옵션을 찾을 수 없습니다.'})
        else:
            category.setdefault('options', [])
            option_ids = [o.get('id') or 0 for o in category['options'] if o.get('id')]
            option_data['id'] = max(option_ids, default=0) + 1
            category['options'].append(option_data)
        cleaned = clean_categories_data(categories)
        if save_additional_option_categories(cleaned):
            _audit_catalog("option", False, item_id=option_id, name=(data or {}).get('name'))
            return jsonify({'success': True, 'message': '옵션이 저장되었습니다.'})
        return jsonify({'success': False, 'message': '옵션 저장에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_delete_option(category_id, option_id):
    try:
        categories = load_additional_option_categories()
        category = next((c for c in categories if c['id'] == category_id), None)
        if not category:
            return jsonify({'success': False, 'message': '카테고리를 찾을 수 없습니다.'})
        category['options'] = [o for o in category['options'] if o.get('id') != option_id]
        if save_additional_option_categories(categories):
            _audit_catalog("option", True, item_id=option_id)
            return jsonify({'success': True, 'message': '옵션이 삭제되었습니다.'})
        return jsonify({'success': False, 'message': '옵션 삭제에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_categories": api_wdcalculator_get_categories,
    "wdcalculator.api_wdcalculator_save_category": api_wdcalculator_save_category,
    "wdcalculator.api_wdcalculator_delete_category": api_wdcalculator_delete_category,
    "wdcalculator.api_wdcalculator_save_option": api_wdcalculator_save_option,
    "wdcalculator.api_wdcalculator_delete_option": api_wdcalculator_delete_option,
}
