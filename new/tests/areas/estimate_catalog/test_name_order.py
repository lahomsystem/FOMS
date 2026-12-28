"""이름에 ① · ² 처럼 숫자로 읽을 수 없는 글자가 있어도 화면이 열리고 목록이 보인다.

옛 화면은 그런 옵션이나 비고가 하나라도 있으면 그 목록을 통째로 비웠고, 제품 이름이면 제품 설정이 열리지 않았다.
"""
from __future__ import annotations

import json
from typing import Any

import pytest

from foms.areas.estimate_catalog.service.display_order import name_key, sorted_by_name
from foms.services.wdcalculator import display_order as old
from wdcalculator_db import wd_calculator_session
from wdcalculator_models import WDCalculatorProductSettings

ODD_NAMES = ["①2단", "3²", "면적 10²", "②"]
SCREENS = ["/wdcalculator/product-settings", "/wdcalculator"]


def _save_everything_named(name: str) -> None:
    group = [{"id": 1, "name": name, "options": [{"id": 1000, "name": name, "price": 1}]}]
    product = {"id": 1, "name": name, "category": name, "pricing_type": "1m", "price_1m": 1}
    wd_calculator_session.query(WDCalculatorProductSettings).delete()
    wd_calculator_session.add(WDCalculatorProductSettings(
        id=1, products=[product], additional_options=group, notes_categories=group))
    wd_calculator_session.commit()


def _in_page_data(name: str) -> str:
    """화면이 스크립트에 넘기는 자료(JSON)에 적히는 꼴."""
    return json.dumps(name)[1:-1]


@pytest.mark.parametrize("name", ODD_NAMES)
def test_screens_open_and_show_the_name(wdcalculator_settings_env: Any, login: Any, modes: dict[str, str], name: str) -> None:
    modes["estimate_catalog"] = modes["estimate"] = "all"
    _save_everything_named(name)
    for screen in SCREENS:
        answer = login.get(screen)
        assert answer.status_code == 200, screen
        assert _in_page_data(name) in answer.get_data(as_text=True), screen


def test_odd_marks_are_compared_as_letters() -> None:
    rows = [{"name": name} for name in ("②", "면적 10²", "면적 9²", "①2단")]
    assert [row["name"] for row in sorted_by_name(rows)] == ["면적 9²", "면적 10²", "①2단", "②"]


@pytest.mark.parametrize("name", ["", None, "폭 1200mm", "TYPE A", "9칸", "٣칸", "m²", "① 2단", 7])
def test_every_other_name_keeps_its_place(name: Any) -> None:
    assert name_key(name) == old.name_key(name)
