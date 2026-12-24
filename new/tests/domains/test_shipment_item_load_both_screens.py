"""제품별 상차지 '두 곳(12)' 화면 — 표 칩 둘 · PC · 태블릿 · 폰 세부 창의 [두 곳에서 나눠 싣기] 단추와 켜짐 · 권한 없으면 단추 없음.

두 곳 고르기는 세부 창에서만 한다(표 줄에는 단추가 없다). 이름은 모두 지어낸 값이다.
되돌리면 실패: 12 인데 표 칩이 하나뿐 · [1][2] 가 안 켜짐 · 세부 창에 단추 없음 · 표 줄에 두 곳 단추가 새어 나옴 ·
읽기만 하는 사람에게 단추가 보임 · 태블릿 · PC 세부 창 상차 칸이 빠짐 · 그날 나가는 제품 밖 제품이 보임.
"""
from __future__ import annotations

import re

from db import db_session
from models import Order
from tests.domains.test_shipment_load_split_screens import _fragment, _login, _order_by_item

BOTH_BTN = "data-load-both"


def _set_both(oid: int) -> str:
    """붙박이장(첫 제품)을 두 곳(12)으로 저장 — 그 제품 uid 를 돌려준다."""
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    uid = sd["items"][0]["uid"]
    sd["shipment"] = {**(sd.get("shipment") or {}), "item_load": {uid: 12}}
    order.structured_data = sd
    db_session.commit()
    return uid


def _row_of(html: str, oid: int) -> str:
    return html.split(f'id="shipment-tgrid-row-{oid}"', 1)[1].split("</tr>", 1)[0]


def _button(html: str, attr: str, uid: str, val: str | None = None) -> str:
    """제품(uid)의 단추 한 개 — ``attr``(data-load-pick 등)을 가진 button 태그 문자열."""
    for tag in re.findall(r"<button[^>]*>", html):
        if attr in tag and f'data-load-ref="{uid}"' in tag and (val is None or f'data-load-val="{val}"' in tag):
            return tag
    raise AssertionError((attr, uid, val))


def test_grid_chip_pair_for_both_and_no_both_button_in_rows(client, monkeypatch):
    """하루치 출고표 — 12 제품은 칩 둘(1 · 2), 줄 단추 [1][2] 둘 다 켜짐. [두 곳] 단추는 표에 없다."""
    _login(client, monkeypatch, username="both-grid")
    oid = _order_by_item("가짜두곳표")
    uid = _set_both(oid)
    html = _fragment(client)
    row = _row_of(html, oid)
    assert BOTH_BTN not in html
    assert 'data-load-all' in row
    # PC 표 — 제품 줄 [1][2] 둘 다 켜짐
    pc = _button(html, "data-load-pick", uid, "1"), _button(html, "data-load-pick", uid, "2")
    assert all('aria-pressed="true"' in tag for tag in pc)
    # 12 가 아닌 제품은 한쪽만 켜짐(대조군)
    other_uid = db_session.get(Order, oid).structured_data["items"][1]["uid"]
    assert 'aria-pressed="false"' in _button(html, "data-load-pick", other_uid, "1")  # 화장대는 2공장뿐
    assert 'aria-pressed="true"' in _button(html, "data-load-pick", other_uid, "2")


def test_pc_sheet_has_both_button_on(client, monkeypatch):
    """PC 세부 창(face=pc) — 제품 줄마다 [1][2] + [두 곳] 단추, 12 제품은 셋 다 켜짐. 바깥 칸은 instant 저장."""
    _login(client, monkeypatch, username="both-pc")
    monkeypatch.setenv("FOMS_SHIP_PHONE_V2_ENABLED", "true")  # PC 창 크기는 스위치 켠 사람만(끈 사람은 지금 서랍 그대로)
    monkeypatch.setenv("FOMS_SHIP_PHONE_V2_COHORT", "all")
    oid = _order_by_item("가짜두곳PC")
    uid = _set_both(oid)
    body = client.get(f"/erp/shipment/tablet-sheet/{oid}?face=pc").get_data(as_text=True)
    assert 'data-load-mode="instant"' in body and f'data-order-id="{oid}"' in body
    both = _button(body, BOTH_BTN, uid)
    assert 'aria-pressed="true"' in both and f'data-load-made="1"' in both and "두 곳에서 나눠 싣기" in body
    assert "ship-load--pc" in body
    assert all('aria-pressed="true"' in _button(body, "data-load-pick", uid, v) for v in ("1", "2"))
    # 12 가 아닌 제품: [두 곳] 꺼짐
    other_uid = db_session.get(Order, oid).structured_data["items"][1]["uid"]
    assert 'aria-pressed="false"' in _button(body, BOTH_BTN, other_uid)
    assert body.count(BOTH_BTN) == 3  # 제품 셋마다 하나
    assert "foms-load-pick.css" in body


def test_tablet_sheet_uses_tab_size_and_only_that_day_products(client, monkeypatch):
    """태블릿 세부 창(face 없음) — 숫자만 있는 tab 크기. 날짜가 나뉜 주문은 그날 제품만(표와 같은 기준)."""
    _login(client, monkeypatch, username="both-tab")
    oid = _order_by_item("가짜두곳태블릿")
    uid = _set_both(oid)
    body = client.get(f"/erp/shipment/tablet-sheet/{oid}").get_data(as_text=True)
    assert "ship-load--tab" in body and "ship-load--pc" not in body
    assert 'aria-pressed="true"' in _button(body, BOTH_BTN, uid)


def test_phone_sheet_has_both_button(client, monkeypatch):
    """폰 세부 창(face=phone) — 제품 줄마다 [두 곳] 단추, 12 제품은 켜짐 · 만든 공장 글은 그대로."""
    _login(client, monkeypatch, username="both-phone")
    monkeypatch.setenv("FOMS_SHIP_PHONE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_SHIP_PHONE_V2_COHORT", "all")
    oid = _order_by_item("가짜두곳폰")
    uid = _set_both(oid)
    res = client.get(f"/erp/shipment/tablet-sheet/{oid}?face=phone")
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert 'data-load-mode="staged"' in body and "공장에서 만듦" in body
    assert 'aria-pressed="true"' in _button(body, BOTH_BTN, uid)
    assert all('aria-pressed="true"' in _button(body, "data-load-pick", uid, v) for v in ("1", "2"))
    assert 'ship-load__both--phone' in body and body.count(BOTH_BTN) == 3


def test_read_only_viewer_sees_chips_without_buttons(client, monkeypatch):
    """출고 수정 권한이 없는 사람(영업팀) — 세 세부 창 모두 단추 없이 칩 둘만."""
    _login(client, monkeypatch, username="both-ro", role="STAFF", team="SALES")
    monkeypatch.setenv("FOMS_SHIP_PHONE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_SHIP_PHONE_V2_COHORT", "all")
    oid = _order_by_item("가짜두곳읽기")
    _set_both(oid)
    for url in (f"/erp/shipment/tablet-sheet/{oid}", f"/erp/shipment/tablet-sheet/{oid}?face=pc",
                f"/erp/shipment/tablet-sheet/{oid}?face=phone"):
        res = client.get(url)
        assert res.status_code == 200, url
        body = res.get_data(as_text=True)
        assert BOTH_BTN not in body and "data-load-pick" not in body, url
        assert 'data-load-place="1"' in body and 'data-load-place="2"' in body, url  # 12 제품 칩 둘


def test_as_order_has_no_load_block(client, monkeypatch):
    """제품 없는 주문 · AS 줄 — 상차 칸이 없다(대조군: 일반 주문엔 있다)."""
    _login(client, monkeypatch, username="both-as")
    oid = _order_by_item("가짜두곳일반")
    assert BOTH_BTN in client.get(f"/erp/shipment/tablet-sheet/{oid}?face=pc").get_data(as_text=True)
    empty = _order_by_item("가짜두곳빈")
    order = db_session.get(Order, empty)
    sd = dict(order.structured_data)
    sd["items"] = []
    order.structured_data = sd
    db_session.commit()
    body = client.get(f"/erp/shipment/tablet-sheet/{empty}?face=pc").get_data(as_text=True)
    assert BOTH_BTN not in body and "ship-sheet-load" not in body
