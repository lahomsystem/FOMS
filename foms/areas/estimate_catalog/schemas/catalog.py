"""단가표에 담는 값의 모양을 다듬는다."""
from __future__ import annotations

from typing import Any

#: 미리 넣어 둔 값을 고르는 규격 칸. 제품 이름은 제품 목록에서, 옵션은 추가 옵션에서 고르므로 여기 없다.
SPEC_PRESET_FIELDS = ("color", "handle", "internal", "misc")
_FIRST_OPTION_ID = 1000


def clean_categories_data(categories: list[Any] | None) -> list[dict[str, Any]]:
    """묶음과 그 안의 옵션에서 아는 칸만 남기고, 번호가 없는 옵션에 번호를 준다."""
    return [
        {"id": category.get("id"), "name": category.get("name") or "",
         "options": _clean_options(category.get("options"), _FIRST_OPTION_ID + position * 100)}
        for position, category in enumerate(categories or []) if category is not None
    ]


def _clean_options(options: Any, first_id: int) -> list[dict[str, Any]]:
    if not isinstance(options, list):
        return []
    known = [option for option in options if isinstance(option, dict)]
    next_id = max(max([o["id"] for o in known if o.get("id") is not None] + [0]) + 1, first_id)
    cleaned = []
    for option in known:
        option_id = option.get("id")
        if option_id is None:
            option_id, next_id = next_id, next_id + 1
        price = option.get("price")
        cleaned.append({"id": option_id, "name": str(option.get("name") or "").strip(),
                        "price": 0.0 if price is None else float(price)})
    return cleaned


def normalize_spec_field_presets(value: Any) -> dict[str, list[dict[str, Any]]]:
    """규격 값을 `{칸: [{id, name}]}` 꼴로 맞춘다. 빈 이름과 되풀이한 이름은 버리고, 모르는 칸도 버린다."""
    given = value if isinstance(value, dict) else {}
    return {field: _clean_presets(given.get(field)) for field in SPEC_PRESET_FIELDS}


def _clean_presets(items: Any) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        return []
    rows = [item if isinstance(item, dict) else {"name": item} for item in items]
    next_id = max([row["id"] for row in rows if row.get("id") is not None], default=0) + 1
    cleaned: dict[str, dict[str, Any]] = {}
    for row in rows:
        name, preset_id = str(row.get("name") or "").strip(), row.get("id")
        if not name or name in cleaned:
            continue
        if preset_id is None:
            preset_id, next_id = next_id, next_id + 1
        cleaned[name] = {"id": int(preset_id), "name": name}
    return list(cleaned.values())
