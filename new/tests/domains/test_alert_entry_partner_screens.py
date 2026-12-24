"""알림으로 들어오면 협력사를 골라 둔 직원에게도 그 주문이 화면에 선다 — 화면을 실제로 불러 잰다(12-19 판정 #57).

사장님 답(12-19 '알림일 때만 그 주문을 보임'): 다른 회사 주문 알림을 눌러도 그 줄이 보이고, 표시(from_alert) 없이
같은 주소로 오면 10-29 설계대로 계속 거른다. 주소 글자 · 한 함수만 보던 시험은 화면이 표시를 무시해도 통과했다.
"""
from __future__ import annotations

from importlib import import_module

import pytest

from db import db_session
from models import Notification, NotificationUserState, Order, User
from foms.services.notifications.measure_same_day import build_measure_same_day_payload

from tests.domains.test_partner_filter_all_tabs import scoped_orders  # noqa: F401 — 같은 가상 주문(두 회사 + 내부)

STAGES = ("MEASURE", "DRAWING", "PRODUCTION", "CONSTRUCTION", "AS_RECEIVED", "COMPLETED")


@pytest.mark.parametrize("path, stage, module", [
    ("/erp/shipment?focus_order={oid}", "CONSTRUCTION", "shipment.dashboard"),
    ("/erp/measurement?focus_order={oid}", "MEASURE", "measurement.dashboard"),
    ("/erp/as?focus_order={oid}", "AS_RECEIVED", None),
    ("/erp/production/home?order={oid}", "PRODUCTION", None),
])
def test_alert_entry_shows_the_other_company_order_on_screen(auth_client, scoped_orders, monkeypatch,  # noqa: F811
                                                             path, stage, module):
    cached: dict = {}

    def cache(key, ttl, compute, **kwargs):
        if key not in cached:
            cached[key] = compute()
        return cached[key]

    if module:
        monkeypatch.setattr(import_module(f"foms.web.{module}"), "get_or_compute_dashboard_slice", cache)
    orgs, ids = scoped_orders
    if path.startswith("/erp/production/home"):
        auth_client.set_cookie("foms_ptr", "fine", domain="localhost")  # 생산은 거르기 단추가 보이는 PC 만 쿠키를 따른다
    auth_client.get(f"{path.split('?')[0]}?partner_org={orgs[0]}")  # 회사 0 을 골라 둔다(30일 쿠키)
    oid = ids[1][STAGES.index(stage)]
    url = path.format(oid=oid)
    plain = auth_client.get(url, follow_redirects=True).get_data(as_text=True)
    assert "SCOPE-COMPANY-1-" not in plain, url  # 표시 없는 길은 계속 거른다
    cached.clear()
    body = auth_client.get(f"{url}&from_alert=1", follow_redirects=True).get_data(as_text=True)
    assert f"SCOPE-COMPANY-1-{stage}" in body, url  # 알림으로 오면 그 주문이 선다


def test_alert_entry_shows_the_other_company_order_in_completion_list(auth_client, scoped_orders):  # noqa: F811
    orgs, ids = scoped_orders
    auth_client.get(f"/erp/completion?partner_org={orgs[0]}")
    oid = ids[1][STAGES.index("COMPLETED")]
    assert not auth_client.get(f"/api/orders/completion?focus_order={oid}").get_json()["orders"]
    rows = auth_client.get(f"/api/orders/completion?focus_order={oid}&from_alert=1").get_json()["orders"]
    assert oid in {row["id"] for row in rows}


@pytest.mark.parametrize("path, stage, module", [
    ("/erp/shipment?focus_order={oid}", "CONSTRUCTION", "shipment.dashboard"),
    ("/erp/measurement?focus_order={oid}", "MEASURE", "measurement.dashboard"),
    ("/erp/as?focus_order={oid}", "AS_RECEIVED", None),
])
def test_mine_only_cookie_still_shows_the_alert_order_on_screen(auth_client, scoped_orders, monkeypatch,  # noqa: F811
                                                                path, stage, module):
    """'내 작업만 보기'를 켠 사람도 알림이 짚은 주문(내 담당 아님)이 화면에 선다(12-19 판정 #59)."""
    if module:
        monkeypatch.setattr(import_module(f"foms.web.{module}"), "get_or_compute_dashboard_slice",
                            lambda key, ttl, compute, **kw: compute())
    _orgs, ids = scoped_orders
    auth_client.set_cookie("erp_mine_only", "1", domain="localhost")
    base = path.split("?")[0]
    assert "INTERNAL-" not in auth_client.get(base, follow_redirects=True).get_data(as_text=True)  # 대조: 켜면 남의 주문은 숨는다
    oid = ids[2][STAGES.index(stage)]
    body = auth_client.get(f"{path.format(oid=oid)}&from_alert=1", follow_redirects=True).get_data(as_text=True)
    assert f"INTERNAL-{stage}" in body, path


def test_mine_only_cookie_still_shows_the_alert_order_in_completion_list(auth_client, scoped_orders):  # noqa: F811
    _orgs, ids = scoped_orders
    auth_client.set_cookie("erp_mine_only", "1", domain="localhost")
    oid = ids[2][STAGES.index("COMPLETED")]
    assert oid not in {row["id"] for row in auth_client.get("/api/orders/completion").get_json()["orders"]}
    rows = auth_client.get(f"/api/orders/completion?focus_order={oid}&from_alert=1").get_json()["orders"]
    assert oid in {row["id"] for row in rows}


def test_same_day_measure_popup_button_shows_the_other_company_order(auth_client, scoped_orders, monkeypatch):  # noqa: F811
    """당일 실측 긴급 추가 빨간 창 [실측 카드 열기]는 소켓의 order_url 로 바로 간다 — 그 주소로도 그 줄이 선다(12-19 판정 #60)."""
    monkeypatch.setattr(import_module("foms.web.measurement.dashboard"), "get_or_compute_dashboard_slice",
                        lambda key, ttl, compute, **kw: compute())
    orgs, ids = scoped_orders
    auth_client.get(f"/erp/measurement?partner_org={orgs[0]}")  # 회사 0 을 골라 둔다
    oid = ids[1][STAGES.index("MEASURE")]
    url = build_measure_same_day_payload(db_session.get(Order, oid), notification_id=1, added_by="시험",
                                         added_at=None)["order_url"]
    body = auth_client.get(url, follow_redirects=True).get_data(as_text=True)
    assert "SCOPE-COMPANY-1-MEASURE" in body, url


@pytest.mark.parametrize("ua", ["Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile"])
def test_bell_open_route_carries_the_mark_and_the_other_company_order_shows(auth_client, scoped_orders, monkeypatch, ua):  # noqa: F811
    """폰 알림 · 알림 창이 지나는 여는 길(/erp/notifications/<id>/open)을 실제로 불러 끝 화면까지 잰다(12-19 판정 #61)."""
    monkeypatch.setattr(import_module("foms.web.shipment.dashboard"), "get_or_compute_dashboard_slice",
                        lambda key, ttl, compute, **kw: compute())
    orgs, ids = scoped_orders
    auth_client.get(f"/erp/shipment?partner_org={orgs[0]}")  # 회사 0 을 골라 둔다
    oid = ids[1][STAGES.index("CONSTRUCTION")]
    admin = db_session.query(User).filter_by(username="testadmin").one()
    note = Notification(notification_type="SHIPMENT_ORDER_CHANGED", order_id=oid, title="출고 변경", message="시험")
    db_session.add(note)
    db_session.flush()
    db_session.add(NotificationUserState(notification_id=note.id, user_id=admin.id, recipient_source="TEST"))
    db_session.commit()
    res = auth_client.get(f"/erp/notifications/{note.id}/open", headers={"User-Agent": ua})
    where = res.headers["Location"]
    assert f"focus_order={oid}" in where and "from_alert=1" in where, where
    body = auth_client.get(where, headers={"User-Agent": ua}, follow_redirects=True).get_data(as_text=True)
    assert "SCOPE-COMPANY-1-CONSTRUCTION" in body, where
