"""시공시간 두 칸(주문 화면 schedule.construction.time · 출고 화면 shipment.construction_time) 상호 반영."""

from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.orders.construction_time_mirror import mirrored_construction_time
from models import Order


def _order(sd):
    order = Order(received_date="2026-12-01", customer_name="시간 고객", phone="010-0000-0000",
                  address="서울", product="붙박이장", status="RECEIVED", is_erp_order=True,
                  structured_data=sd, erp_stage_code="RECEIVED")
    db_session.add(order)
    db_session.commit()
    return order


def _save(order, fn):
    sd = copy.deepcopy(order.structured_data)
    fn(sd)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    db_session.refresh(order)
    return order.structured_data


def test_shipment_edit_reaches_order_screen_as_direct_value(app):
    with app.app_context():
        order = _order({"schedule": {"construction": {"date": "2026-12-05", "time": "오전"}},
                        "shipment": {"construction_time": "오전"}})
        sd = _save(order, lambda s: s["shipment"].__setitem__("construction_time", "10:00"))
        assert sd["schedule"]["construction"]["time"] == "10:00"


def test_order_screen_edit_reaches_shipment(app):
    with app.app_context():
        order = _order({"schedule": {"construction": {"time": ""}}, "shipment": {}})
        sd = _save(order, lambda s: s["schedule"]["construction"].__setitem__("time", "오후"))
        assert sd["shipment"]["construction_time"] == "오후"


def test_rules():
    assert mirrored_construction_time({}, {"schedule": {"construction": {"time": "종일"}}}) == ("shipment", "종일")
    same = {"schedule": {"construction": {"time": "오전"}}, "shipment": {"construction_time": "오전"}}
    assert mirrored_construction_time(same, same) is None
    old = {"schedule": {"construction": {"time": "오전"}}, "shipment": {"construction_time": "오전"}}
    new = {"schedule": {"construction": {"time": ""}}, "shipment": {"construction_time": "오전"}}
    assert mirrored_construction_time(old, new) == ("shipment", "")


def test_shipment_screen_shows_order_time_when_own_cell_empty():
    """옛 데이터(출고 칸 빔)도 출고 화면에 주문 화면 시간이 보인다(2026-12-02 운영 신고)."""
    import pathlib

    tpl = pathlib.Path("templates/shipment/partials/dashboard_main.html").read_text(encoding="utf-8")
    assert "shipment.get('construction_time') or (((sd.get('schedule')" in tpl
    js = pathlib.Path("static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    assert "sd?.schedule?.construction?.time || sd?.shipment?.construction_time" in js
