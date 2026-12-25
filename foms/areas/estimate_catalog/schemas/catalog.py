"""단가표에 담는 값의 이름과 모양을 다듬는다."""

import copy

# ERP 현장 스펙 프리셋을 관리하는 필드 화이트리스트 (제품명=products, 옵션=additional_options 재사용)
SPEC_PRESET_FIELDS = ('color', 'handle', 'internal', 'misc')


def clean_categories_data(categories):
    """카테고리 데이터에서 JSON 직렬화 불가능한 값 제거 및 id 자동 생성"""
    if not categories:
        return []
    cleaned = []
    base_option_id = 1000
    for cat_idx, category in enumerate(categories):
        if category is None:
            continue
        cleaned_category = {
            'id': category.get('id') if category.get('id') is not None else None,
            'name': category.get('name') or '',
            'options': []
        }
        options = category.get('options')
        if options and isinstance(options, list) and len(options) > 0:
            existing_ids = [o.get('id') for o in options if o and isinstance(o, dict) and o.get('id') is not None]
            max_existing_id = max(existing_ids + [0]) if existing_ids else 0
            next_id = max(max_existing_id + 1, base_option_id + (cat_idx * 100))
            for opt_idx, option in enumerate(options):
                if option is None or not isinstance(option, dict):
                    continue
                option_id = option.get('id')
                if option_id is None:
                    option_id = next_id
                    next_id += 1
                cleaned_option = {
                    'id': option_id,
                    'name': str(option.get('name') or '').strip(),
                    'price': float(option.get('price', 0)) if option.get('price') is not None else 0.0
                }
                cleaned_category['options'].append(cleaned_option)
        cleaned.append(cleaned_category)
    return cleaned


def _deepcopy_json(value, default):
    """JSON 직렬화 가능한 값을 안전하게 복사"""
    if value is None:
        return copy.deepcopy(default)
    return copy.deepcopy(value)


def _normalize_spec_field_presets(value):
    """ERP 스펙 필드 프리셋을 {field: [{id, name}]} 형태로 정규화한다.

    화이트리스트(:data:`SPEC_PRESET_FIELDS`) 키만 유지하고, 각 항목은 빈 이름을
    제거하며 누락된 id를 자동 채번한다. dict가 아니거나 손상된 입력은 빈 프리셋으로
    안전하게 환원한다.
    """
    result = {field: [] for field in SPEC_PRESET_FIELDS}
    if not isinstance(value, dict):
        return result
    for field in SPEC_PRESET_FIELDS:
        items = value.get(field)
        if not isinstance(items, list):
            continue
        existing_ids = [
            i.get('id') for i in items
            if isinstance(i, dict) and i.get('id') is not None
        ]
        next_id = (max(existing_ids) + 1) if existing_ids else 1
        cleaned = []
        seen_names = set()
        for item in items:
            if isinstance(item, dict):
                name = str(item.get('name') or '').strip()
                pid = item.get('id')
            else:
                name = str(item or '').strip()
                pid = None
            if not name or name in seen_names:
                continue
            seen_names.add(name)
            if pid is None:
                pid = next_id
                next_id += 1
            cleaned.append({'id': int(pid), 'name': name})
        result[field] = cleaned
    return result


#: 단가표 편집 라우트 → 감사 detail 의 항목 종류.
_CATALOG_KINDS = {
    "product": "제품",
    "category": "카테고리",
    "option": "옵션",
    "notes_category": "비고 카테고리",
    "notes_option": "비고 옵션",
    "spec_field_preset": "규격 프리셋",
}
