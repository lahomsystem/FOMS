"""본 시공자 줄에서 시공자를 고치면 본 시공자 칸만 바뀐다(2026-12-17 사장님 핫픽스 — 김현민 건).

시공한 뒤 AS 가 난 주문은 원래 시공일 출고 줄이 본 시공자(``shipment.main_installers``)를 보인다. 그 줄의 이름판은
``main_row`` 를 실어 보내고, 서버는 본 시공자 칸(품목 칸 포함)만 고친다 — 지금 시공자 칸(AS 담당)은 그대로다.
"""
from __future__ import annotations

from db import db_session
from models import Order
from tests.domains.test_shipment_as_recommendations import _login_cs_staff

U1, U2, U3 = "0a70bd6f-0000-4000-8000-000000000001", "01447e85-0000-4000-8000-000000000002", "728da99b-0000-4000-8000-000000000003"


def _make_order(shipment: dict, items: list | None = None) -> int:
    order = Order(
        received_date="2026-12-01", customer_name="본시공자줄", phone="010-1111-2222", address="Seoul",
        product="부엌가구", status="AS_RECEIVED", is_erp_order=True,
        structured_data={"schedule": {"construction": {"date": "2026-12-16"}}, "items": items or [], "shipment": shipment},
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _shipment(order_id: int) -> dict:
    db_session.expire_all()
    return (db_session.get(Order, order_id).structured_data or {}).get("shipment") or {}


def _items() -> list:
    return [{"uid": U1, "product_name": "부엌가구"}, {"uid": U2, "product_name": "냉장고 베란다장"},
            {"uid": U3, "product_name": "몰딩여닫이"}]


def test_품목마다_나눈_본_시공자_줄은_본_시공자_칸만_고친다(client) -> None:
    _login_cs_staff(client, "main-row-split")
    oid = _make_order({
        "construction_workers": [],
        "main_installers": ["송민규", "우정하"],
        "main_item_workers": {U1: ["송민규"], U2: ["송민규"], U3: ["우정하"]},
        "main_installers_until": "2026-12-16",
    }, _items())
    resp = client.post(f"/api/erp/shipment/update/{oid}", json={"item_workers": {U3: ["김대수"]}, "main_row": True})
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()["data"]
    assert data["construction_workers"] == ["송민규", "김대수"]
    ship = _shipment(oid)
    assert ship["main_installers"] == ["송민규", "김대수"]
    assert ship["main_item_workers"][U3] == ["김대수"] and ship["main_item_workers"][U1] == ["송민규"]
    assert ship["construction_workers"] == [] and "item_workers" not in ship  # AS 담당 칸은 그대로
    assert ship["main_installers_until"] == "2026-12-16"


def test_안_나눈_본_시공자_줄은_본_시공자_이름만_바꾸고_AS_담당은_그대로(client) -> None:
    _login_cs_staff(client, "main-row-plain")
    oid = _make_order({"construction_workers": ["AS기사"], "main_installers": ["송민규"]})
    resp = client.post(f"/api/erp/shipment/update/{oid}", json={"construction_workers": ["김대수"], "main_row": True})
    assert resp.status_code == 200, resp.get_json()
    ship = _shipment(oid)
    assert ship["main_installers"] == ["김대수"] and ship["construction_workers"] == ["AS기사"]


def test_보통_저장은_지금_시공자_칸을_고친다(client) -> None:
    """대조군 — main_row 없이 보내면 예전처럼 지금 시공자 칸(AS 담당)이 바뀌고 본 시공자 칸은 그대로."""
    _login_cs_staff(client, "main-row-control")
    oid = _make_order({"construction_workers": ["AS기사"], "main_installers": ["송민규"]})
    resp = client.post(f"/api/erp/shipment/update/{oid}", json={"construction_workers": ["김대수"]})
    assert resp.status_code == 200, resp.get_json()
    ship = _shipment(oid)
    assert ship["main_installers"] == ["송민규"] and ship["construction_workers"] == ["김대수"]


def test_본_시공자_줄_저장_거절(client) -> None:
    _login_cs_staff(client, "main-row-refuse")
    oid = _make_order({"construction_workers": ["AS기사"], "main_installers": ["송민규"]})
    empty = client.post(f"/api/erp/shipment/update/{oid}", json={"construction_workers": [], "main_row": True})
    assert empty.status_code == 422 and empty.get_json()["code"] == "MAIN_ROW_EMPTY"
    other = client.post(f"/api/erp/shipment/update/{oid}", json={"construction_time": "오후", "main_row": True})
    assert other.status_code == 400 and other.get_json()["code"] == "MAIN_ROW_ONLY_WORKERS"
    plain = _make_order({"construction_workers": ["AS기사"]})
    missing = client.post(f"/api/erp/shipment/update/{plain}", json={"construction_workers": ["김대수"], "main_row": True})
    assert missing.status_code == 422 and missing.get_json()["code"] == "MAIN_ROW_MISSING"
    ship = _shipment(oid)
    assert ship["main_installers"] == ["송민규"] and ship["construction_workers"] == ["AS기사"]
