"""출고 접힌 제품 글 앞 공장 칩(사장님 2026-12-07) — 태블릿 출고표 접힌 칸 · 새 폰 출고 목록 줄. 공장별로 한 번씩.

2공장 도면이 묶인 주문만 칩이 나오고, 1공장뿐인 주문 · 날은 한 글자도 안 나온다(모양 파일도 안 싣는다). 쿼리는 0 더함.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from foms.services.production.factory_chip import factory_order_chips
from tests.domains.test_shipment_load_split_screens import F1, F2, _fragment, _login, _order_by_item
from tests.domains.test_shipment_phone_schedule import _d, _get
from tests.domains.test_shipment_phone_schedule import _login as _phone_login

CSS = "css/components/foms-load-split.css"


def test_order_chips_once_per_factory():
    both = [{1: 1, 2: 1}, {2: 1}, {}]
    assert str(factory_order_chips(both)) == F1 + F2 + " "
    assert str(factory_order_chips([{2: 1}, {2: 3}])) == F2 + " "  # 모두 2공장 = 칩 하나
    assert str(factory_order_chips([{1: 1}])) == F1 + " "
    for empty in (None, [], [{}, {}], "x", {2: 1}):
        assert factory_order_chips(empty) == ""


def test_tablet_grid_folded_product_has_chips_only_for_second_factory(client, monkeypatch):
    _login(client, monkeypatch, username="order-fac-grid")
    _order_by_item("가짜접힘칩")
    html = _fragment(client)
    assert f'<td class="foms-tablet-shipgrid__product">{F1}{F2} 붙박이장 외 2</td>' in html


def test_tablet_grid_folded_product_plain_without_chips(client, monkeypatch):
    _login(client, monkeypatch, username="order-fac-grid-none")
    _order_by_item("가짜접힘평범", f2=False)
    html = _fragment(client)
    assert '<td class="foms-tablet-shipgrid__product">붙박이장 외 2</td>' in html
    assert "foms-fac" not in html


def test_phone_rows_have_chips_and_css_only_with_second_factory(client, monkeypatch):
    _phone_login(client, monkeypatch, on=True, team="CS")
    _order_by_item("가짜폰칩")
    body = _get(client, f"/erp/shipment?date={_d(0)}")
    assert f'<span class="ship-ph-row__pr">{F1}{F2} 붙박이장 외 2</span>' in body
    assert body.count(CSS) >= 1


def test_phone_rows_plain_day_has_no_trace(client, monkeypatch):
    _phone_login(client, monkeypatch, on=True, team="CS")
    _order_by_item("가짜폰평범", f2=False)
    body = _get(client, f"/erp/shipment?date={_d(0)}")
    assert '<span class="ship-ph-row__pr">붙박이장 외 2</span>' in body
    assert "foms-fac" not in body and CSS not in body
