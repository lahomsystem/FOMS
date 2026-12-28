"""제품 줄 공장 칩 재료(출고 화면 시안 2, 사장님 2026-12-07) — ``drawing_factory_items.factory_by_item`` · ``factory_tag`` · 칩 거르개.

되돌리면 실패: 한 공장뿐인 제품에 장 수가 붙음 · 둘로 갈린 제품에 장 수가 안 붙음 · 도면이 안 묶인 제품에 칩이 생김 ·
2공장 장이 없는 주문에 재료가 생김(1공장뿐인 화면은 바이트 그대로여야 한다). 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from foms.services.orders.drawing_factory_items import factory_by_item, factory_tag
from foms.services.production.factory_chip import factory_item_chips


def _file(code: str, uids: list[str] | None = None) -> dict:
    f = {"key": f"orders/x/drawing/{code}.png", "filename": f"{code}.png", "sheet_id": f"{code}-s"}
    if uids is not None:
        f["item_uids"] = uids
    return f


def _sd(files: list[dict], second: list[str]) -> dict:
    """items 3개(uid a · b · c) + 도면 장들 + 2공장으로 돌린 시트 id 들."""
    return {
        "items": [{"uid": u, "product_name": n} for u, n in (("ua", "붙박이장"), ("ub", "화장대"), ("uc", "신발장"))],
        "drawing_current_files": files,
        "drawing_factory": {"sheets": {f"{c}-s": 2 for c in second}, "files": {}},
    }


def test_one_factory_split_and_unbound_product():
    sd = _sd([_file("f0", ["ua"]), _file("f1", ["ua"]), _file("f2", ["ub"])], second=["f1", "f2"])
    got = factory_by_item(sd)
    assert got["ua"] == {1: 1, 2: 1}  # 두 공장으로 갈린 제품 — 장 수가 붙는다
    assert got["ub"] == {2: 1}  # 한 공장뿐
    assert "uc" not in got  # 도면이 안 묶인 제품 — 칩 없음


def test_no_second_factory_gives_nothing():
    sd = _sd([_file("f0", ["ua"]), _file("f1", ["ub"])], second=[])
    assert factory_by_item(sd) == {} and factory_tag(sd) == ""
    assert factory_by_item(None) == {} and factory_by_item({}) == {} and factory_tag("x") == ""


def test_wizard_product_index_ties_sheet_to_item():
    """item_uids 가 없으면 마법사 시트의 product_index 로 이어진다(uid 없는 옛 품목은 ``idx:<자리>``)."""
    sd = {"items": [{"product_name": "붙박이장"}, {"product_name": "화장대"}],
          "drawing_wizard": {"sheets": [{"id": "w1-s", "product_index": 1}]},
          "drawing_current_files": [_file("w1")], "drawing_factory": {"sheets": {"w1-s": 2}, "files": {}}}
    assert factory_by_item(sd) == {"idx:1": {2: 1}}


def test_factory_tag_only2_vs_mixed():
    mixed = _sd([_file("f0", ["ua"]), _file("f1", ["ub"])], second=["f1"])
    only2 = _sd([_file("f0", ["ua"]), _file("f1", ["ub"])], second=["f0", "f1"])
    assert factory_tag(mixed) == "mixed"
    assert factory_tag(only2) == "only2"


def test_item_chips_markup():
    one = '<em class="foms-fac foms-fac--2">2공장</em> '
    both = '<em class="foms-fac foms-fac--1">1공장 1장</em><em class="foms-fac foms-fac--2">2공장 2장</em> '
    assert str(factory_item_chips({2: 1})) == one  # 한 공장 — 장 수 없음
    assert str(factory_item_chips({1: 1, 2: 2})) == both
    assert str(factory_item_chips({1: 1})) == '<em class="foms-fac foms-fac--1">1공장</em> '
    assert factory_item_chips(None) == "" and factory_item_chips({}) == "" and factory_item_chips("x") == ""
