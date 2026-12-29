"""품목 "도면 없음" — 도면 마법사에서 흐리게 · 공장(생산) 카드 품목에서 빠짐 (설계서 2026-12-16-blank-drawing-sheets (B)).

되돌리면 실패: 마법사 품목 목록 응답에 no_drawing 이 안 실림 · 마법사 목록 줄이 흐려지지 않음 / "도면 없음" 글이 안 붙음 ·
공장 카드 품목 글 · 규격 · 칩에서 "도면 없음" 품목이 안 빠짐 · 다른 화면(시공 · 도면 마감 알림)까지 빠짐.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

from foms.api.drawing.wizard import _build_products
from foms.services.orders.item_no_drawing import drop_no_drawing
from foms.services.production.factory_item_chips import item_factory_chips
from foms.services.production_dashboard_display import (
    _enrich_one_production_order,
    _production_first_item,
    _production_product_label,
)

ROOT = Path(__file__).resolve().parents[2]
WIZARD_JS = (ROOT / "static/js/drawing/wizard.js").read_text(encoding="utf-8")
WIZARD_CSS = (ROOT / "static/css/contexts/drawing/wizard.css").read_text(encoding="utf-8")
TPL = (ROOT / "templates/drawing/wizard.html").read_text(encoding="utf-8")

UID_A, UID_B, UID_C = ("a" * 36, "b" * 36, "c" * 36)


def _sd(first_no_drawing: bool = True) -> dict:
    return {"items": [
        {"uid": UID_A, "product_name": "운임추가", "no_drawing": first_no_drawing},   # 맨 앞 — 대표 품목이 바뀌는지 본다
        {"uid": UID_B, "product_name": "슬라이딩", "width": "2400", "depth": "600", "height": "2300"},
        {"uid": UID_C, "product_name": "붙박이", "width": "1800", "depth": "600", "height": "2300"},
    ]}


def test_drop_no_drawing_keeps_order_and_others():
    items = _sd()["items"]
    assert [i["product_name"] for i in drop_no_drawing(items)] == ["슬라이딩", "붙박이"]
    assert drop_no_drawing(_sd(False)["items"]) == _sd(False)["items"]    # 표시가 없으면 그대로
    assert drop_no_drawing(None) == []


def test_drop_no_drawing_keeps_everything_when_every_item_is_marked():
    only = [{"product_name": "운임추가", "no_drawing": True}, {"product_name": "철거비", "no_drawing": True}]
    assert drop_no_drawing(only) == only    # 카드 품목 칸이 통째로 비지 않게


def test_production_first_item_drops_only_when_asked():
    first, items = _production_first_item(_sd(), drawn_only=True)
    assert first["product_name"] == "슬라이딩"
    assert _production_product_label(items) == "슬라이딩, 붙박이"
    # 시공 · 도면 마감 알림 같은 다른 화면은 기본값이라 그대로 — 주문 · 견적 · 출고 화면에 번지지 않는다
    first_all, items_all = _production_first_item(_sd())
    assert first_all["product_name"] == "운임추가"
    assert _production_product_label(items_all) == "운임추가, 슬라이딩, 붙박이"


def test_factory_card_row_label_spec_and_material_skip_the_marked_item():
    order = SimpleNamespace(id=1, status="PRODUCTION", is_erp_order=True, structured_data=_sd(), erp_stage_code="PRODUCTION", is_self_measurement=False)
    row = _enrich_one_production_order(order, _sd(), "제작대기", 0, {})
    assert row["v3_product_label"] == "슬라이딩, 붙박이"
    assert "2400" in row["v3_spec_display"]
    plain = _enrich_one_production_order(order, _sd(False), "제작대기", 0, {})
    assert plain["v3_product_label"] == "운임추가, 슬라이딩, 붙박이"    # 표시 없는 주문은 그대로


def test_factory_item_chips_skip_the_marked_item():
    sd = _sd()
    sd["drawing_current_files"] = [{"key": "k/0.png", "filename": "0.png", "sheet_id": "sheet-0", "item_uids": [UID_B]}]
    assert [c["name"] for c in item_factory_chips(sd) or []] == ["슬라이딩", "붙박이"]
    sd2 = _sd(False)
    sd2["drawing_current_files"] = sd["drawing_current_files"]
    assert [c["name"] for c in item_factory_chips(sd2) or []] == ["운임추가", "슬라이딩", "붙박이"]


def test_wizard_products_carry_no_drawing_only_when_marked():
    order = SimpleNamespace(id=None, structured_data=_sd())    # id 없음 = 첨부 조회 없이 품목만 만든다
    products = _build_products(None, order)
    assert [p["index"] for p in products] == [0, 1, 2]    # 번호는 주문 품목 순서 그대로(빼지 않는다)
    assert products[0]["no_drawing"] is True
    assert "no_drawing" not in products[1] and "no_drawing" not in products[2]
    assert products[1]["spec"] == "2400×600×2300"


def test_wizard_list_dims_the_row_and_tags_it_without_inline_style():
    m = re.search(r"function renderProducts\(\) \{(.*?)\n  \}\n", WIZARD_JS, re.S)
    assert m, "renderProducts not found"
    body = m.group(1)
    assert "p.no_drawing" in body
    assert "dws-product-nodraw" in body and "dws-product-nodraw-tag" in body
    assert "'도면 없음'" in body
    assert ".style" not in body and "cssText" not in body    # 인라인 스타일 금지 — 클래스만
    assert ".dws-product-nodraw " in WIZARD_CSS or ".dws-product-nodraw\n" in WIZARD_CSS
    assert ".dws-product-nodraw-tag {" in WIZARD_CSS
    assert "opacity" in WIZARD_CSS.split(".dws-product-nodraw .dws-product-num")[1].split("}")[0]


def test_wizard_never_builds_sheets_from_the_product_list():
    """품목마다 시트를 깔아 주는 길이 없다 — 시트는 품목을 눌렀을 때만 생긴다. 이미 이어진 시트는 지우지 않는다."""
    assert "products.forEach" in WIZARD_JS and WIZARD_JS.count("products.forEach") == 1    # 목록 그리기 하나뿐
    m = re.search(r"products\.forEach\(function \(p\) \{(.*?)\n    \}\);\n    syncProductActive", WIZARD_JS, re.S)
    assert m and "newSheet(" not in m.group(1) and "state.sheets.push" not in m.group(1)
    assert "no_drawing" not in re.search(r"function onProductClick.*?\n  \}\n", WIZARD_JS, re.S).group(0)   # 이미 이어진 시트로 전환은 그대로


def test_template_pins_follow_the_changed_assets():
    assert "js/drawing/wizard.js') }}?v=20261229a" in TPL
    assert "css/contexts/drawing/wizard.css') }}?v=20261229a" in TPL
