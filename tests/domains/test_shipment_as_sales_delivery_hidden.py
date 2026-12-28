"""출고 스케줄 — AS 탭 "영업/택배" 전달 건은 출고 표에 AS 줄로 뜨지 않는다(2026-12-16 사장님
"영업전달 건은 영업팀이 고객에게 전달하는 건이라 출고 스케줄에 뜨면 안 돼").

견본: 같은 AS 방문일에 보통 AS 건 하나(대조군 — 그대로 뜸)와 영업전달 건 하나(``shipment.sales_delivery``).
영업전달 참 값은 AS 탭 분류와 같은 true/1/yes 집합이다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import itertools

import pytest

from db import db_session
from foms.services.shipment_dashboard_helpers import shipment_as_visit_condition
from foms.services.datetime_kst import get_today_kst
from models import Order, OrderScheduleDate
from tests.support.session_login import login_admin_user

_seq = itertools.count(1)


def _as_order(name: str, day: str, sales_delivery: object = None) -> int:
    shipment: dict = {"construction_workers": [], "as_content": "가짜 AS 내용"}
    if sales_delivery is not None:
        shipment["sales_delivery"] = sales_delivery
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": name}},
        "workflow": {"stage": "COMPLETED"},
        "items": [{"product_name": "가짜장", "spec_width": "1000", "quantity": 1}],
        "site": {"address_full": "가짜시 가짜구 전달로 1"},
        "schedule": {"as_visit": {"date": day, "type": "AS"}},
        "shipment": shipment,
    }
    order = Order(received_date=day, customer_name=name, phone="010-0000-0000", address="가짜시 가짜구",
                  product="가짜장", status="AS_RECEIVED", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="COMPLETED")
    db_session.add(order)
    db_session.flush()
    exists = db_session.query(OrderScheduleDate).filter_by(order_id=order.id, kind="as_visit", date=day).first()
    if not exists:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="as_visit", date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


@pytest.mark.parametrize("flag", [True, "true", "1", "yes"])
def test_condition_drops_sales_delivery_keeps_plain_as(client, flag: object) -> None:
    day = get_today_kst().isoformat()
    n = next(_seq)
    plain = _as_order(f"가짜보통AS{n}", day)
    falsy = _as_order(f"가짜끈전달{n}", day, sales_delivery=False)
    sales = _as_order(f"가짜영업전달{n}", day, sales_delivery=flag)
    ids = {
        oid for (oid,) in db_session.query(Order.id)
        .join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
        .filter(Order.id.in_([plain, falsy, sales]), shipment_as_visit_condition(OrderScheduleDate.kind))
    }
    assert ids == {plain, falsy}


def test_shipment_page_hides_sales_delivery_as_row(client) -> None:
    login_admin_user(client, f"ship_sd_admin_{next(_seq)}", name="가짜관리자")
    day = get_today_kst().isoformat()
    n = next(_seq)
    _as_order(f"가짜보통AS줄{n}", day)
    _as_order(f"가짜영업전달줄{n}", day, sales_delivery=True)

    body = client.get(f"/erp/shipment?date={day}").get_data(as_text=True)

    assert f"가짜보통AS줄{n}" in body
    assert f"가짜영업전달줄{n}" not in body


def _old_flow_as_order(name: str, day: str, sales_delivery: object = None) -> int:
    """옛 흐름 AS — 방문일을 시공일 칸에 적은 주문(본 흐름 닫힘이라 시공일 줄도 AS 줄로 뜬다)."""
    shipment: dict = {"construction_workers": [], "as_content": "가짜 AS 내용"}
    if sales_delivery is not None:
        shipment["sales_delivery"] = sales_delivery
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": name}},
        "workflow": {"stage": "COMPLETED"},
        "items": [{"product_name": "가짜장", "spec_width": "1000", "quantity": 1}],
        "site": {"address_full": "가짜시 가짜구 전달로 2"},
        "schedule": {"construction": {"date": day}},
        "shipment": shipment,
    }
    order = Order(received_date=day, customer_name=name, phone="010-0000-0000", address="가짜시 가짜구",
                  product="가짜장", status="AS_RECEIVED", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="COMPLETED")
    db_session.add(order)
    db_session.flush()
    exists = db_session.query(OrderScheduleDate).filter_by(order_id=order.id, kind="construction", date=day).first()
    if not exists:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def test_shipment_page_hides_old_flow_sales_delivery_as_row(client) -> None:
    """시공일 칸에 적힌 옛 흐름 AS 도 영업전달이면 출고 표에 안 뜬다(보통 옛 AS 는 그대로 뜬다)."""
    login_admin_user(client, f"ship_sd_admin_{next(_seq)}", name="가짜관리자")
    day = get_today_kst().isoformat()
    n = next(_seq)
    _old_flow_as_order(f"가짜옛AS줄{n}", day)
    _old_flow_as_order(f"가짜옛영업전달줄{n}", day, sales_delivery=True)

    body = client.get(f"/erp/shipment?date={day}").get_data(as_text=True)

    assert f"가짜옛AS줄{n}" in body
    assert f"가짜옛영업전달줄{n}" not in body


def test_shipment_search_finds_sales_delivery(client, monkeypatch) -> None:
    """검색하면 영업/택배 전달 건도 나온다(사장님 2026-12-28 "검색할 때만 나오게"). 하루 보기에서는 계속 빠진다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "false")
    login_admin_user(client, f"ship_sd_admin_{next(_seq)}", name="가짜관리자")
    day = get_today_kst().isoformat()
    n = next(_seq)
    ids = [_as_order(f"가짜찾는전달{n}", day, sales_delivery=True),
           _old_flow_as_order(f"가짜찾는전달{n}", day, sales_delivery=True)]

    found = client.get(f"/erp/shipment?q=가짜찾는전달{n}&date={day}").get_data(as_text=True)
    daily = client.get(f"/erp/shipment?date={day}").get_data(as_text=True)

    assert all(f'id="shipment-row-{i}"' in found for i in ids) and "<strong>2건</strong>" in found
    assert not any(f'id="shipment-row-{i}"' in daily for i in ids)


def test_home_calendar_and_order_list_skip_sales_delivery(client) -> None:
    """홈 달력 AS 수 · 그날 AS 목록 · 주문 목록 AS 거르기도 영업/택배 전달 건을 뺀다(사장님 2026-12-16 "홈 달력 AS 건수도 빼기")."""
    from foms.services.orders import dashboard_control_tower as tower
    from foms.services.orders.dashboard_read_model import _as_visit_order_id_query

    day = get_today_kst().isoformat()
    n = next(_seq)
    plain = _as_order(f"가짜홈보통AS{n}", day)
    sales = _as_order(f"가짜홈영업전달{n}", day, sales_delivery=True)
    base = db_session.query(Order).filter(Order.id.in_([plain, sales]))

    _meas, _cons, as_by = tower._day_counts(base, [day])
    assert as_by.get(day) == 1
    assert tower._as_visit_order_ids_for_date(base, day) == [plain]
    listed = {oid for (oid,) in _as_visit_order_id_query(db_session, day).filter(
        OrderScheduleDate.order_id.in_([plain, sales]))}
    assert listed == {plain}


def test_shipment_date_button_as_count_skips_old_flow_sales_delivery(client) -> None:
    """날짜 단추 "AS n" 도 옛 흐름 영업전달 건을 세지 않는다(보통 옛 AS 는 센다)."""
    import datetime

    from foms.services.shipment_read_model import compute_shipment_panel_aggregates

    day = get_today_kst()
    n = next(_seq)
    plain = db_session.get(Order, _old_flow_as_order(f"가짜단추옛AS{n}", day.isoformat()))
    sales = db_session.get(Order, _old_flow_as_order(f"가짜단추영업전달{n}", day.isoformat(), sales_delivery="yes"))
    agg = compute_shipment_panel_aggregates([plain, sales], day, day + datetime.timedelta(days=1), {})
    assert agg["as_visit_counts"].get(day.isoformat()) == 1
