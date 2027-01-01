"""추가 옵션 묶음과 옵션을 읽고 저장하고 지우는 주소."""
from __future__ import annotations

from flask import Response, jsonify, request

from foms.areas.estimate_catalog.queries.settings import (
    load_additional_option_categories,
    lock_catalog,
    save_additional_option_categories,
)
from foms.areas.estimate_catalog.routes.answers import catalog_change, record_change, refused, saved
from foms.areas.estimate_catalog.schemas.catalog import clean_categories_data
from foms.areas.estimate_catalog.service.for_screens import options_in_order
from foms.areas.estimate_catalog.service.save_options import drop_option, put_category, put_option
from foms.core.auth import login_required


@login_required
def api_wdcalculator_get_categories() -> Response:
    """모든 추가 옵션. 화면에 보이는 차례와 같다. 주문 화면도 부른다."""
    return jsonify({"success": True, "categories": options_in_order()})


@login_required
@catalog_change
def api_wdcalculator_save_category() -> Response:
    """옵션 묶음을 고치거나 더한다. 고쳤을 때만 고친 묶음을 함께 돌려준다."""
    lock_catalog()
    sent, categories = request.get_json(), load_additional_option_categories()
    put_category(categories, sent)
    categories, category_id = clean_categories_data(categories), sent.get("id")
    if not save_additional_option_categories(categories):
        return refused("카테고리 저장에 실패했습니다.")
    record_change("category", item_id=category_id, name=sent["name"].strip())
    changed = next((c for c in categories if c["id"] == category_id), None) if category_id else None
    return saved("카테고리가 저장되었습니다.", **({"category": changed} if changed else {}))


@login_required
@catalog_change
def api_wdcalculator_delete_category(category_id: int) -> Response:
    """옵션 묶음을 지운다."""
    lock_catalog()
    if not save_additional_option_categories([c for c in load_additional_option_categories() if c["id"] != category_id]):
        return refused("카테고리 삭제에 실패했습니다.")
    record_change("category", deleted=True, item_id=category_id)
    return saved("카테고리가 삭제되었습니다.")


@login_required
@catalog_change
def api_wdcalculator_save_option(category_id: int) -> Response:
    """묶음 안의 옵션을 고치거나 더한다."""
    lock_catalog()
    sent, categories = request.get_json(), load_additional_option_categories()
    put_option(categories, category_id, sent)
    if not save_additional_option_categories(categories):
        return refused("옵션 저장에 실패했습니다.")
    record_change("option", item_id=sent.get("id"), name=sent["name"])
    return saved("옵션이 저장되었습니다.")


@login_required
@catalog_change
def api_wdcalculator_delete_option(category_id: int, option_id: int) -> Response:
    """묶음 안의 옵션을 지운다."""
    lock_catalog()
    categories = load_additional_option_categories()
    drop_option(categories, category_id, option_id)
    if not save_additional_option_categories(categories):
        return refused("옵션 삭제에 실패했습니다.")
    record_change("option", deleted=True, item_id=option_id)
    return saved("옵션이 삭제되었습니다.")


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_categories": api_wdcalculator_get_categories,
    "wdcalculator.api_wdcalculator_save_category": api_wdcalculator_save_category,
    "wdcalculator.api_wdcalculator_delete_category": api_wdcalculator_delete_category,
    "wdcalculator.api_wdcalculator_save_option": api_wdcalculator_save_option,
    "wdcalculator.api_wdcalculator_delete_option": api_wdcalculator_delete_option,
}
