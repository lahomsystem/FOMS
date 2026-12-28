"""규격 칸에 미리 넣어 둔 값을 고친 묶음을 만든다. 저장은 하지 않는다."""
from __future__ import annotations

from typing import Any

from foms.areas.estimate_catalog.schemas.catalog import SPEC_PRESET_FIELDS
from foms.areas.estimate_catalog.service.refusal import CatalogRefusedError

Presets = dict[str, list[dict[str, Any]]]


def known_field(field: str | None) -> str:
    """규격 칸 이름을 확인한다.

    Raises:
        CatalogRefusedError: 모르는 칸일 때.
    """
    name = (field or "").strip()
    if name not in SPEC_PRESET_FIELDS:
        raise CatalogRefusedError("지원하지 않는 스펙 필드입니다.")
    return name


def replace_presets(presets: Presets, field: str, values: list[Any]) -> None:
    """한 칸의 값을 통째로 바꾼다."""
    presets[field] = [{"name": str(value or "").strip()} for value in values]


def put_preset(presets: Presets, field: str, sent: dict[str, Any]) -> str:
    """값 하나를 고치거나 더하고, 다듬은 이름을 돌려준다."""
    name = (sent.get("name") or "").strip()
    if not name:
        raise CatalogRefusedError("값을 입력해주세요.")
    rows, preset_id = presets[field], sent.get("id")
    if not preset_id:
        rows.append({"id": max([row["id"] for row in rows] + [0]) + 1, "name": name})
        return name
    preset = next((row for row in rows if row["id"] == preset_id), None)
    if not preset:
        raise CatalogRefusedError("프리셋을 찾을 수 없습니다.")
    preset["name"] = name
    return name
