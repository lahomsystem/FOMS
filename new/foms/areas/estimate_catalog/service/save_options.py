"""추가 옵션 묶음과 옵션을 고친 목록을 만든다. 저장은 하지 않는다."""
from __future__ import annotations

from typing import Any

from foms.areas.estimate_catalog.service.refusal import CatalogRefusedError

Row = dict[str, Any]
CATEGORY_NOT_FOUND = "카테고리를 찾을 수 없습니다."


def put_category(categories: list[Row], sent: Row | None) -> None:
    """묶음을 고치거나 더한다. 번호 없이 이미 있는 이름을 보내면 그 묶음에 옵션만 더한다."""
    if not sent:
        raise CatalogRefusedError("데이터가 없습니다.")
    if not sent.get("name"):
        raise CatalogRefusedError("카테고리명을 입력해주세요.")
    name, options, category_id = sent["name"].strip(), sent.get("options", []), sent.get("id")
    if category_id:
        category = find(categories, category_id)
        category["name"] = name
        _add_new_options(category, options)
        return
    same_name = next((c for c in categories if c.get("name") == name), None)
    if same_name:
        _add_new_options(same_name, options)
        return
    _add_category(categories, name, options)


def put_option(categories: list[Row], category_id: int, sent: Row | None) -> None:
    """옵션 하나를 고치거나 더한다."""
    if not sent or not sent.get("name"):
        raise CatalogRefusedError("옵션명을 입력해주세요.")
    if sent.get("price") is None:
        raise CatalogRefusedError("가격을 입력해주세요.")
    category = find(categories, category_id)
    options = category.setdefault("options", [])
    option = {"name": sent["name"].strip(), "price": int(float(sent["price"]))}
    option_id = sent.get("id")
    if not option_id:
        options.append({**option, "id": _next_id(options)})
        return
    position = next((i for i, row in enumerate(options) if row.get("id") == option_id), None)
    if position is None:
        raise CatalogRefusedError("옵션을 찾을 수 없습니다.")
    # 고쳐도 번호는 그대로 둔다. 회사 지식이 옵션을 번호로 가리킨다.
    options[position] = {**option, "id": option_id}


def drop_option(categories: list[Row], category_id: int, option_id: int) -> None:
    """옵션 하나를 뺀다. 그런 옵션이 없어도 거절하지 않는다."""
    category = find(categories, category_id)
    category["options"] = [option for option in category["options"] if option.get("id") != option_id]


def find(categories: list[Row], category_id: Any) -> Row:
    """번호로 묶음을 찾는다.

    Raises:
        CatalogRefusedError: 그런 묶음이 없을 때.
    """
    category = next((c for c in categories if c.get("id") == category_id), None)
    if not category:
        raise CatalogRefusedError(CATEGORY_NOT_FOUND)
    return category


def _add_new_options(category: Row, options: list[Row] | None) -> None:
    """번호 없는 옵션만 더한다. 번호가 있는 것은 이미 있는 옵션이라 여기서 고치지 않는다."""
    existing = category.get("options", [])
    for option in options or []:
        if not option.get("id"):
            option["id"] = _next_id(existing)
            existing.append(option)
    category["options"] = existing


def _add_category(categories: list[Row], name: str, options: list[Row]) -> None:
    category = {"name": name, "options": options, "id": max([c.get("id", 0) for c in categories], default=0) + 1}
    others = [option for c in categories for option in c.get("options") or []]
    for option in options:
        if not option.get("id"):
            option["id"] = _next_id([*others, *options])
    categories.append(category)


def _next_id(options: list[Row]) -> int:
    return max([option["id"] for option in options if option.get("id")], default=0) + 1
