"""단가표를 아직 저장한 적이 없을 때 처음 채울 값을 파일에서 읽는다."""
from __future__ import annotations

import json
import logging
from typing import Any

from foms.areas.estimate_catalog.schemas.catalog import clean_categories_data, normalize_spec_field_presets
from foms.core.settings import data_file

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


def seed_products() -> list[dict[str, Any]]:
    """처음 채울 제품."""
    return _load_json_file("products.json", "products")


def seed_options() -> list[dict[str, Any]]:
    """처음 채울 추가 옵션 묶음."""
    return clean_categories_data(_load_json_file("additional_options.json", "categories"))


def seed_notes() -> list[dict[str, Any]]:
    """처음 채울 비고 묶음."""
    return clean_categories_data(_load_json_file("notes_categories.json", "categories"))


def seed_spec_field_presets() -> dict[str, list[dict[str, Any]]]:
    """처음 채울 규격 값."""
    return normalize_spec_field_presets(_load_json_file("spec_field_presets.json", "spec_field_presets"))


def _load_json_file(name: str, key: str) -> Any:
    """파일이 없거나 읽지 못하면 빈 목록이다. 단가표를 못 읽는다고 화면이 멈추면 안 된다."""
    path = data_file(name)
    if not path.exists():
        return []
    try:
        return json.loads(_text_of(path.read_bytes())).get(key, [])
    except Exception:
        logger.exception("시드용 JSON 파일 로드 실패: %s", path)
        return []


def _text_of(raw: bytes) -> str:
    """윈도우 메모장으로 고친 파일은 cp949 일 수 있다."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp949")
