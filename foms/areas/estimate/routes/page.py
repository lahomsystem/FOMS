"""견적 계산기 화면의 주소."""

from flask import render_template

from foms.api.wdcalculator.blueprint import (
    clean_categories_data,
    load_additional_option_categories,
    load_notes_categories,
)
from foms.core.auth import login_required
from foms.services.wdcalculator.display_order import sorted_categories


@login_required
def wdcalculator():
    """견적 계산 메인 페이지"""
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
    return render_template('wdcalculator/calculator.html', categories=categories, notes_categories=notes_categories)


NEW_VIEWS = {
    "wdcalculator.wdcalculator": wdcalculator,
}
