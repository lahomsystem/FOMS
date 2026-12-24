"""시공일을 저장할 때 시간 칸을 안 보내면 적어 둔 시공시간이 그대로 남는다.

영업 '내 할 일'은 시공일만 보낸다. 출고 화면은 시간 칸을 늘 함께 보내므로, 빈칸으로 보내면 지금처럼 지운다.
"""
from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order
from tests.support.session_login import login_user as _login
from tests.support.users import make_user as _user


def _order_with_time(time: str) -> int:
    order = Order(
        received_date="2026-07-01", customer_name="합성손님", phone="010-0000-0000", address="합성 주소",
        product="붙박이장", status="PRODUCTION", erp_stage_code="PRODUCTION", manager_name="담당", is_erp_order=True,
        structured_data={"workflow": {"stage": "PRODUCTION"}, "items": [], "shipment": {},
                         "schedule": {"construction": {"date": "", "time": time}}})
    db_session.add(order)
    db_session.commit()
    return order.id


@pytest.mark.parametrize(("who", "sent", "saved"), [
    ("mv_time_kept", {}, "오전"), ("mv_time_cleared", {"time": ""}, ""), ("mv_time_changed", {"time": "오후"}, "오후"),
])
def test_시간_칸을_빼고_보내면_적어_둔_시간을_그대로_둔다(client, who, sent, saved):
    _login(client, _user(who))
    order_id = _order_with_time("오전")
    day = (get_today_kst() + datetime.timedelta(days=4)).isoformat()
    resp = client.post(f"/api/orders/{order_id}/construction-schedule", json={"date": day, **sent})
    assert resp.status_code == 200, resp.get_json()
    db_session.expire_all()
    schedule = db_session.get(Order, order_id).structured_data["schedule"]["construction"]
    assert (schedule["date"], schedule["time"]) == (day, saved)
