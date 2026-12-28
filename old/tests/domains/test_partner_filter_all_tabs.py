"""Company isolation across ERP tabs, financial populations and query budgets."""
from __future__ import annotations

import datetime as dt

import pytest
from sqlalchemy import event

from db import db_session
from models import PartnerOrg
from foms.services.datetime_kst import get_today_kst
from tests.domains.test_settlement_aggregation import _money, _seed_order
from tests.support import drawing_workbench_paths, settlement_paths


@pytest.fixture
def scoped_orders(auth_client):
    """Seed matching stages for two companies and an internal control population."""
    orgs = [PartnerOrg(name=f"SCOPE-COMPANY-{i}") for i in range(2)]
    db_session.add_all(orgs)
    db_session.flush()
    today = get_today_kst().isoformat()
    result = []
    for company in [*orgs, None]:
        group = []
        name = company.name if company else "INTERNAL"
        for stage in ("MEASURE", "DRAWING", "PRODUCTION", "CONSTRUCTION", "AS_RECEIVED", "COMPLETED"):
            row = _seed_order(completion=today, status=stage, stage=stage,
                              customer_name=f"{name}-{stage}", sd=_money(1000, 100), commit=False)
            row.partner_org_id = company.id if company else None
            row.created_at = dt.datetime.now()
            row.structured_data = {**row.structured_data, "workflow": {"stage": stage},
                                   "parties": {"customer": {"name": row.customer_name, "phone": row.phone}},
                                   "schedule": {"measurement": {"date": today}, "construction": {"date": today}},
                                   "items": [{"name": "가상붙박이장", "product_name": "가상붙박이장", "price": 1000}]}
            group.append(row)
        result.append(group)
    db_session.flush()
    db_session.commit()
    return [org.id for org in orgs], [[row.id for row in group] for group in result]


#: 생산은 2026-11-27 부터 첫 화면(/erp/production/home)뿐이다 — 옛 보드(/erp/production/dashboard)는 없앴다.
@pytest.mark.parametrize("path", [
    "/erp/dashboard", "/erp/measurement", "/erp/drawing-workbench", "/erp/production/home",
    "/erp/shipment", "/erp/as", "/erp/construction/dashboard",
    "/erp/history/?from_dashboard=1",
])
def test_each_tab_filters_rows_and_rejects_foreign_focus(auth_client, scoped_orders, monkeypatch, path):
    from importlib import import_module

    modules = {"/erp/dashboard": "orders.dashboard", "/erp/measurement": "measurement.dashboard",
               "/erp/drawing-workbench": "drawing.workbench",
               "/erp/shipment": "shipment.dashboard", "/erp/construction/dashboard": "construction.dashboard",
               "/erp/history/?from_dashboard=1": "orders.history"}
    cached = {}

    def cache(key, ttl, compute, **kwargs):
        if key not in cached:
            cached[key] = compute()
        return cached[key]

    if path in modules:
        target = (drawing_workbench_paths.patch_target("list_cache") if path == "/erp/drawing-workbench"
                  else (import_module(f"foms.web.{modules[path]}"), "get_or_compute_dashboard_slice"))
        monkeypatch.setattr(*target, cache)
    orgs, ids = scoped_orders
    if path == "/erp/production/home":
        auth_client.set_cookie("foms_ptr", "fine", domain="localhost")  # 생산은 거르기 단추가 보이는 PC 만 쿠키를 따른다
    sep = "&" if "?" in path else "?"
    response = auth_client.get(f"{path}{sep}partner_org={orgs[0]}")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "SCOPE-COMPANY-0-" in body, path
    assert "SCOPE-COMPANY-1-" not in body, path
    assert "INTERNAL-" not in body, path
    body = auth_client.get(f"{path}{sep}focus_order={ids[1][0]}").get_data(as_text=True)
    assert "SCOPE-COMPANY-1-" not in body and "INTERNAL-" not in body
    body = auth_client.get(f"{path}{sep}partner_org={orgs[1]}").get_data(as_text=True)
    assert "SCOPE-COMPANY-1-" in body
    assert "SCOPE-COMPANY-0-" not in body and "INTERNAL-" not in body
    # An ordinary tab link carries the persisted selection without URL propagation.
    body = auth_client.get(path).get_data(as_text=True)
    assert "SCOPE-COMPANY-0-" not in body and "INTERNAL-" not in body


def test_production_tablet_ignores_hidden_partner_cookie(auth_client, scoped_orders):
    """2026-12-14 운영: 검수 태블릿에 남은 협력사 쿠키가 생산 홈을 협력사 주문 3건으로 줄였다(태블릿엔 거르기 단추가 없다)."""
    orgs, _ids = scoped_orders
    auth_client.get(f"/erp/production/home?partner_org={orgs[0]}")  # 쿠키가 심긴다
    auth_client.set_cookie("foms_ptr", "coarse", domain="localhost")
    body = auth_client.get("/erp/production/home").get_data(as_text=True)
    assert "INTERNAL-PRODUCTION" in body and "SCOPE-COMPANY-1-PRODUCTION" in body
    body = auth_client.get(f"/erp/production/home?partner_org={orgs[0]}").get_data(as_text=True)
    assert "INTERNAL-" not in body and "SCOPE-COMPANY-1-" not in body  # 주소에 적은 거르기는 그대로 먹는다


def test_as_alert_keeps_its_mark_when_sent_to_the_right_tab(auth_client, scoped_orders):
    """12-19 판정 #56: AS 알림이 그 주문 탭(완료)으로 다시 보낼 때 알림 표시를 잃어 협력사 거르기가 다시 켜졌다.

    사장님 답 '알림일 때만 그 주문을 보임' — 다시 보낸 주소에도 표시가 남아 그 주문이 보이고, 표시 없는 길은 계속 거른다.
    """
    from models import Order

    orgs, ids = scoped_orders
    row = db_session.get(Order, ids[1][4])  # 다른 회사(1)의 AS 주문을 '완료' 탭 주문으로
    row.status, row.as_completed_date = "AS_COMPLETED", get_today_kst().isoformat()
    row.as_axis_status = "COMPLETED"  # 완료 탭은 AS 축 칸도 본다(AS-AXIS-01)
    oid = row.id
    db_session.commit()
    auth_client.get(f"/erp/as?partner_org={orgs[0]}")  # 회사 0 을 골라 둔다(쿠키)
    sent = auth_client.get(f"/erp/as?focus_order={oid}&from_alert=1")
    assert sent.status_code == 302 and "tab=completed" in sent.location and "from_alert=1" in sent.location
    with auth_client.application.test_request_context(sent.location, headers={"Cookie": f"foms_partner_org={orgs[0]}"}):
        from flask import request
        from foms.services.common.partner_order_filter import partner_filter_value
        assert partner_filter_value(request) == ""  # 다시 보낸 화면에서도 그 한 번은 쿠키를 쉰다
    body = auth_client.get(sent.location).get_data(as_text=True)
    assert "SCOPE-COMPANY-1-AS_RECEIVED" in body  # 다시 보낸 완료 탭 화면을 실제로 불러 그 주문이 서는지 잰다(12-19 판정 #60)
    unmarked = sent.location.replace("&from_alert=1", "").replace("from_alert=1&", "")
    assert "SCOPE-COMPANY-1-AS_RECEIVED" not in auth_client.get(unmarked).get_data(as_text=True)  # 대조: 표시를 떼면 거른다
    plain = auth_client.get(f"/erp/as?focus_order={oid}")
    assert plain.status_code == 200  # 표시 없는 길은 10-29 설계대로 거른다 — 다른 회사 주문이라 그 탭으로 보내지도 않는다


def test_completion_api_and_csv_use_cookie_scope(auth_client, scoped_orders):
    orgs, ids = scoped_orders
    auth_client.get(f"/erp/completion?partner_org={orgs[0]}")
    response = auth_client.get(f"/api/orders/completion?focus_order={ids[1][-1]}")
    assert response.status_code == 200
    assert not response.get_json()["orders"]
    rows = auth_client.get("/api/orders/completion").get_json()["orders"]
    assert {row["id"] for row in rows} <= set(ids[0])
    assert rows
    response = auth_client.get("/erp/completion/export.csv")
    assert response.status_code == 200 and response.mimetype == "text/csv"
    csv = response.get_data(as_text=True)
    assert "SCOPE-COMPANY-0-" in csv
    assert "SCOPE-COMPANY-1-" not in csv and "INTERNAL-" not in csv


@pytest.mark.parametrize("service", ["aggregate", "rows", "products"])
def test_financial_queries_scope_before_projection_without_extra_queries(auth_client, scoped_orders, service):
    orgs, ids = scoped_orders
    calls = {"aggregate": settlement_paths.aggregate_settlement, "rows": settlement_paths.list_settlement_rows,
             "products": settlement_paths.aggregate_products}
    statements = []
    engine = db_session.get_bind()
    month = get_today_kst().strftime("%Y-%m")
    kwargs = {"month_from": month, "month_to": month} if service == "aggregate" else {}

    def record(conn, cursor, sql, parameters, context, executemany):
        statements.append(sql)

    event.listen(engine, "before_cursor_execute", record)
    try:
        off = calls[service](db_session, **kwargs)
        off_count = len(statements)
        statements.clear()
        on = calls[service](db_session, partner_org=str(orgs[0]), **kwargs)
        assert len(statements) == off_count
        orders_sql = [sql for sql in statements if "FROM orders" in sql]
        assert orders_sql and all("orders.partner_org_id =" in sql for sql in orders_sql)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    if service == "aggregate":
        assert sum(row["count"] for row in off["stages"]) > 0
        assert sum(row["count"] for row in on["stages"]) * 3 == sum(row["count"] for row in off["stages"])
        assert sum(row["amount"] for row in on["stages"]) * 3 == sum(row["amount"] for row in off["stages"])
    elif service == "rows":
        assert on["total_count"] * 3 == off["total_count"]
        assert {row["order_id"] for row in on["rows"]} <= set(ids[0])
    else:
        assert on["allocation_check"]["orders"] * 3 == off["allocation_check"]["orders"]


@pytest.mark.parametrize("path", ["/api/settlement/aggregates", "/api/settlement/rows", "/api/settlement/products"])
def test_financial_endpoints_forward_persisted_company(auth_client, scoped_orders, monkeypatch, path):
    orgs, _ = scoped_orders
    seen = []
    for name in ("api.aggregate_settlement", "api.list_settlement_rows", "api.aggregate_products"):
        monkeypatch.setattr(*settlement_paths.patch_target(name), lambda *a, **kw: seen.append(kw["partner_org"]) or {})
    auth_client.get(f"/erp/settlement?partner_org={orgs[0]}")
    assert auth_client.get(path).status_code == 200
    assert seen == [str(orgs[0])]


def test_mobile_menu_reuses_company_query_and_channel_totals_do_not_leak(auth_client, scoped_orders):
    from bs4 import BeautifulSoup

    orgs, _ = scoped_orders
    response = auth_client.get(f"/erp/settlement?partner_org={orgs[0]}")
    soup = BeautifulSoup(response.get_data(as_text=True), "html.parser")
    assert soup.select_one("[data-partner-channel-notice]")
    assert not soup.select_one('[data-settlement-tab="channel"]')
    assert auth_client.get("/api/settlement/channel").status_code == 400
    assert auth_client.get("/api/settlement/channel/export.csv").status_code == 400
    auth_client.get("/erp/settlement?partner_org=")
    assert auth_client.get("/api/settlement/channel").status_code == 200


@pytest.mark.parametrize("path", ["/erp/measurement", "/erp/completion", "/erp/settlement"])
def test_mobile_filter_preserves_controls_and_does_not_query_orgs_in_fragments(auth_client, scoped_orders, monkeypatch, path):
    from bs4 import BeautifulSoup
    from models import User

    orgs, _ = scoped_orders
    user = db_session.query(User).filter_by(username="testadmin").one()
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    sql = []
    engine = db_session.get_bind()

    def record(conn, cursor, statement, parameters, context, executemany):
        if "FROM partner_orgs" in statement:
            sql.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        response = auth_client.get(f"{path}?partner_org={orgs[0]}")
        assert len(sql) == 1
        soup = BeautifulSoup(response.get_data(as_text=True), "html.parser")
        header = soup.select_one(".erp-mobile-shell-header")
        assert header and header.select_one('[data-foms-partner-open][aria-pressed="true"]')
        for selector in ("[data-foms-urgent-open]", "[data-foms-mytasks-toggle]", "[data-foms-search-open]", "[data-foms-notif-open]"):
            assert header.select_one(selector)
        sql.clear()
        response = auth_client.get(f"{path}?view=fragment", headers={"X-FOMS-ERP-SHELL": "1"})
        assert response.status_code == 200
        assert not sql
    finally:
        event.remove(engine, "before_cursor_execute", record)


@pytest.mark.parametrize("path", [
    "/erp/dashboard", "/erp/measurement", "/erp/drawing-workbench", "/erp/production/home",
    "/erp/shipment", "/erp/as", "/erp/construction/dashboard", "/erp/completion", "/erp/history/",
])
def test_company_filter_does_not_add_database_round_trips(auth_client, scoped_orders, path):
    orgs, _ = scoped_orders
    engine = db_session.get_bind()
    statements = []

    def record(conn, cursor, sql, parameters, context, executemany):
        if sql.lstrip().upper().startswith("SELECT"):
            statements.append(sql)

    event.listen(engine, "before_cursor_execute", record)
    try:
        counts = []
        for company in ("", str(orgs[0])):
            statements.clear()
            params = {"partner_org": company, "view": "fragment", "from_dashboard": "1"}
            if path == "/erp/history/":
                params["q"] = "SCOPE"
            response = auth_client.get(path, query_string=params,
                                       headers={"X-FOMS-ERP-SHELL": "1"})
            assert response.status_code == 200
            counts.append(len(statements))
        assert counts[1] <= counts[0], (path, counts)
    finally:
        event.remove(engine, "before_cursor_execute", record)
