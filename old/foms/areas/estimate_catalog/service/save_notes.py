"""비고 묶음과 비고를 고친 목록을 만든다. 저장은 하지 않는다."""
from __future__ import annotations

from typing import Any

from foms.areas.estimate_catalog.service.refusal import CatalogRefusedError
from foms.areas.estimate_catalog.service.save_options import find

Row = dict[str, Any]


def put_notes_category(categories: list[Row], sent: Row | None) -> Row:
    """비고 묶음을 고치거나 더하고, 그 묶음을 돌려준다."""
    if not sent or not sent.get("name"):
        raise CatalogRefusedError("카테고리명을 입력해주세요.")
    name = sent["name"].strip()
    if not sent.get("id"):
        category = {"name": name, "options": sent.get("options", []),
                    "id": max([c.get("id", 0) for c in categories] + [0]) + 1}
        categories.append(category)
        return category
    category = find(categories, sent["id"])
    category["name"] = name
    if sent.get("options") is not None:
        category["options"] = sent["options"]
    return category


def put_note(categories: list[Row], category_id: int, sent: Row | None) -> Row:
    """비고 하나를 고치거나 더하고, 화면에 돌려줄 값을 준다. 고칠 때는 번호를 돌려주지 않는다."""
    if not sent or not sent.get("name"):
        raise CatalogRefusedError("옵션명을 입력해주세요.")
    options = find(categories, category_id).setdefault("options", [])
    note: Row = {"name": sent["name"].strip(), "price": 0}
    note_id = sent.get("id")
    if not note_id:
        note["id"] = _next_id(options)
        options.append(note)
        return note
    saved = next((option for option in options if option.get("id") == note_id), None)
    if not saved:
        raise CatalogRefusedError("옵션을 찾을 수 없습니다.")
    saved.update(note)
    return note


def drop_note(categories: list[Row], category_id: int, note_id: int) -> None:
    """비고 하나를 뺀다. 그 번호가 없으면 몇 번째 줄인지로 보고 뺀다. 번호 없이 저장된 옛 비고를 지우는 길이다."""
    category = find(categories, category_id)
    options = category["options"]
    remaining = [option for option in options if int(option["id"]) != note_id]
    if len(remaining) == len(options):
        if not 0 <= note_id < len(options):
            raise CatalogRefusedError(f"삭제할 옵션을 찾을 수 없습니다. (option_id: {note_id})")
        remaining = [option for position, option in enumerate(options) if position != note_id]
    category["options"] = remaining


def _next_id(options: list[Row]) -> int:
    return max([option["id"] for option in options if option.get("id") is not None] + [0]) + 1
