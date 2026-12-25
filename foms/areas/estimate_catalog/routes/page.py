"""제품 설정 화면의 주소."""

from flask import render_template

from foms.areas.estimate_catalog.queries.settings import (
    load_additional_option_categories,
    load_notes_categories,
    load_products,
    load_spec_field_presets,
)
from foms.areas.estimate_catalog.schemas.catalog import _normalize_spec_field_presets, clean_categories_data
from foms.areas.estimate_catalog.service.display_order import name_key, sorted_categories
from foms.core.auth import login_required


@login_required
def wdcalculator_product_settings():
    """제품 설정 페이지"""
    try:
        products = load_products() or []
    except Exception:
        products = []
    # 제품 목록 정렬: 카테고리 → 제품명 순(미분류는 맨 뒤) — 한글(ㄱㄴㄷ) 먼저, 그다음 영문(abc).
    def _product_sort_key(product):
        category = str((product or {}).get('category') or '').strip()
        return (category == '', name_key(category), name_key((product or {}).get('name')))
    products = sorted(products, key=_product_sort_key)
    try:
        categories = load_additional_option_categories()
        categories = sorted_categories(clean_categories_data(categories or []))  # 한글 먼저, 그다음 영문
    except Exception:
        categories = []
    try:
        notes_categories = load_notes_categories()
        notes_categories = sorted_categories(clean_categories_data(notes_categories or []))
    except Exception:
        notes_categories = []
    try:
        spec_field_presets = load_spec_field_presets()
    except Exception:
        spec_field_presets = _normalize_spec_field_presets({})
    return render_template(
        'wdcalculator/product_settings.html',
        products=products,
        categories=categories,
        notes_categories=notes_categories,
        spec_field_presets=spec_field_presets,
    )


NEW_VIEWS = {
    "wdcalculator.wdcalculator_product_settings": wdcalculator_product_settings,
}
