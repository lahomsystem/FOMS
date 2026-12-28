"""단가표를 화면에 보일 차례로 준다. 다른 구역(견적 계산기)도 이 문으로만 읽는다."""
from __future__ import annotations

from typing import Any

from foms.areas.estimate_catalog.queries.settings import load_additional_option_categories, load_notes_categories
from foms.areas.estimate_catalog.service.display_order import sorted_categories


def options_in_order() -> list[dict[str, Any]]:
    """추가 옵션 묶음. 못 읽으면 기록을 남기고 빈 목록이다."""
    return sorted_categories(load_additional_option_categories())


def notes_in_order() -> list[dict[str, Any]]:
    """비고 묶음. 못 읽으면 기록을 남기고 빈 목록이다."""
    return sorted_categories(load_notes_categories())
