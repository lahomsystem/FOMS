"""폰 출고 세부 창 [시공자 고르기] — PC 이름판을 폰에서는 아래에서 올라오는 시트로(제품마다 지정).

- 세부 창(face=phone)에 data-ship-worker-cell 단추가 그려진다(주문 번호 · 판 번호 · 지금 시공자 · 자수).
- 제품이 둘 이상이면 제품마다 단추(data-item-index)와 이름판 자료(data-items).
- 지정 권한이 없으면(영업팀 보기만) 단추가 없다. 화면 뿌리에 사람 목록 · 권한이 실린다.
견본 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import html
import json
import re

from db import db_session
from models import Order
from tests.domains.test_shipment_phone_schedule import _d, _get, _login, _order, _seed, _sheet


def _two_items(oid: int) -> None:
    order = db_session.get(Order, oid)
    sd = json.loads(json.dumps(order.structured_data))
    sd["items"] = [{"product_name": "가짜장", "spec_width": "1200", "quantity": 1},
                   {"product_name": "가짜신발장", "spec_width": "900", "quantity": 1}]
    order.structured_data = sd
    db_session.commit()


def test_세부_창에_시공자_고르기_단추가_그려진다(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True, team="CS")
    body = _sheet(client, ids["ready"], _d(0))
    assert "data-ship-worker-cell" in body and f'data-order-id="{ids["ready"]}"' in body
    cell = re.search(r"<button[^>]*data-ship-worker-cell[^>]*>", body).group(0)
    assert "data-version=" in cell and "시공자 바꾸기" in body
    assert json.loads(html.unescape(re.search(r"data-workers='([^']*)'", cell).group(1))) == ["가짜박기사"]
    assert "data-item-index" not in body  # 제품 하나 = 단추 하나


def test_제품이_둘이면_제품마다_단추와_이름판_자료(app, client, monkeypatch):
    ids = _seed()
    _two_items(ids["ready"])
    _login(client, monkeypatch, on=True, team="CS")
    body = _sheet(client, ids["ready"], _d(0))
    assert body.count("data-item-index=") == 2 and "data-items=" in body
    assert "가짜신발장" in body and "data-iw-label=" in body


def test_화면_뿌리에_사람_목록과_권한이_실린다(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=True, team="CS")
    page = _get(client, "/erp/shipment")
    root = re.search(r"<section[^>]*data-ship-ph[^>]*>", page).group(0)
    people = json.loads(html.unescape(re.search(r"data-ship-people='([^']*)'", root).group(1)))
    assert "가짜박기사" in [p["name"] for p in people] and 'data-ship-can-assign="true"' in root


def test_지정_권한이_없으면_단추가_없다(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True, team="SALES")
    body = _sheet(client, ids["ready"], _d(0))
    assert "data-ship-worker-cell" not in body
