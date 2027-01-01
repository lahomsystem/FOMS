"""비고 묶음과 비고를 읽고 저장하고 지우는 주소."""
from __future__ import annotations

from flask import Response, jsonify, request

from foms.areas.estimate_catalog.queries.settings import (
    load_notes_categories,
    lock_catalog,
    save_notes_categories,
)
from foms.areas.estimate_catalog.routes.answers import catalog_change, record_change, refused, saved
from foms.areas.estimate_catalog.service.save_notes import drop_note, put_note, put_notes_category
from foms.core.auth import login_required


@login_required
def api_wdcalculator_get_notes_categories() -> Response:
    """모든 비고 묶음."""
    return jsonify({"success": True, "categories": load_notes_categories()})


@login_required
@catalog_change
def api_wdcalculator_save_notes_category() -> Response:
    """비고 묶음을 고치거나 더한다. 옛 코드가 기록을 남기지 않던 자리라 그대로 남기지 않는다."""
    lock_catalog()
    categories = load_notes_categories()
    category = put_notes_category(categories, request.get_json())
    if not save_notes_categories(categories):
        return refused("비고 카테고리 저장에 실패했습니다.")
    return saved("비고 카테고리가 저장되었습니다.", category={
        "id": category["id"], "name": category["name"], "options": category.get("options") or []})


@login_required
@catalog_change
def api_wdcalculator_delete_notes_category(category_id: int) -> Response:
    """비고 묶음을 지운다."""
    lock_catalog()
    if not save_notes_categories([c for c in load_notes_categories() if c["id"] != category_id]):
        return refused("비고 카테고리 삭제에 실패했습니다.")
    record_change("notes_category", deleted=True, item_id=category_id)
    return saved("비고 카테고리가 삭제되었습니다.")


@login_required
@catalog_change
def api_wdcalculator_save_notes_option(category_id: int) -> Response:
    """묶음 안의 비고를 고치거나 더한다."""
    lock_catalog()
    categories = load_notes_categories()
    note = put_note(categories, category_id, request.get_json())
    if not save_notes_categories(categories):
        return refused("비고 옵션 저장에 실패했습니다.")
    record_change("notes_option", item_id=note.get("id"), name=note["name"])
    return saved("비고 옵션이 저장되었습니다.", option=note)


@login_required
@catalog_change
def api_wdcalculator_delete_notes_option(category_id: int, option_id: int) -> Response:
    """묶음 안의 비고를 지운다."""
    lock_catalog()
    categories = load_notes_categories()
    drop_note(categories, category_id, option_id)
    if not save_notes_categories(categories):
        return refused("비고 옵션 삭제에 실패했습니다.")
    record_change("notes_option", deleted=True, item_id=option_id)
    return saved("비고 옵션이 삭제되었습니다.")


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_notes_categories": api_wdcalculator_get_notes_categories,
    "wdcalculator.api_wdcalculator_save_notes_category": api_wdcalculator_save_notes_category,
    "wdcalculator.api_wdcalculator_delete_notes_category": api_wdcalculator_delete_notes_category,
    "wdcalculator.api_wdcalculator_save_notes_option": api_wdcalculator_save_notes_option,
    "wdcalculator.api_wdcalculator_delete_notes_option": api_wdcalculator_delete_notes_option,
}
