"""재시공 접수 창과 건에 남는 장 크기 — 주문 마법사 주문은 크기가 품목의 ``spec_rows`` 에만 있다.

스테이징 진행 품목 845개 중 655개가 이 방식인데 재시공이 품목 맨 위 칸(spec_width 등)만 읽어 크기가 비었다.
크기 글 규칙은 저장소 공용(``format_spec_rows_display`` — 가로 · 깊이 · 높이 순)을 같이 쓴다.
화면 네 곳(폰 접수 창 · 도면 카드 · 공장 카드 · 폰 재방문 카드)은 접수 창 자료와 건에 남은 ``spec`` 글 하나만 읽는다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.orders import remake_state as rs
from tests.domains.test_remake_api import _login, _register, _reload  # noqa: F401  (autouse 스위치는 아래서 다시 켠다)
from models import Order


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _wizard_order() -> int:
    sd = {"workflow": {"stage": "CONSTRUCTION"}, "shipment": {"construction_workers": ["가짜기사"]},
          "parties": {"customer": {"name": "가짜고객"}},
          "items": [
              {"uid": "u-wiz", "product_name": "가짜 상부장", "quantity": 1,
               "spec_rows": [{"spec_width": "900", "spec_depth": "350", "spec_height": ""}]},
              {"uid": "u-multi", "product_name": "가짜 붙박이장", "quantity": 1,
               "spec_rows": [{"spec_width": "1200", "spec_depth": "600", "spec_height": "2100"},
                             {"spec_width": "800", "spec_depth": "600", "spec_height": "2100"}]},
              {"uid": "u-old", "product_name": "가짜 신발장", "quantity": 1, "spec_width": "700", "spec_depth": "300"},
              {"uid": "u-none", "product_name": "가짜 문짝", "quantity": 1},
          ]}
    order = Order(received_date="2026-11-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code="CONSTRUCTION", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def test_form_shows_spec_rows_size(client) -> None:
    _login(client)
    oid = _wizard_order()
    items = client.get(f"/api/orders/{oid}/remake/form").get_json()["data"]["items"]
    assert [i["spec"] for i in items] == ["900 x 350", "1200 x 600 x 2100 / 800 x 600 x 2100", "700 x 300", ""]


def test_registered_cycle_keeps_spec_rows_size(client) -> None:
    _login(client)
    oid = _wizard_order()
    resp = client.post(f"/api/orders/{oid}/remake", json={"item_refs": ["idx:0", "idx:2"], "reason": "make", "note": "가짜"})
    assert resp.get_json()["success"] is True
    cycle = rs.open_cycle(_reload(oid).structured_data)
    assert [i["spec"] for i in cycle["items"]] == ["900 x 350", "700 x 300"]
    # 폰 재방문 카드가 읽는 값
    assert rs.card_view(_reload(oid).structured_data)["specs"] == ["900 x 350", "700 x 300"]
