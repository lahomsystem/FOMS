"""도면팀이 '내 것만'을 켜도 도면 담당을 아직 안 정한 주문은 보인다(사장님 2026-12-28, 주문 6732)."""
from __future__ import annotations

import re

import pytest

from db import db_session
from foms.services.common import dashboard_cache as dc
from models import Order
from tests.support.drawing_fix_workbench_seed import login, make_user

ROW_ID = re.compile(r'class="form-check-input order-checkbox" value="(\d+)"')


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _order(name, stage="DRAWING", **document):
    order = Order(customer_name=name, phone="010-0000-0000", address="서울", product="붙박이장", status="RECEIVED",
                  received_date="2026-12-01", is_erp_order=True, erp_stage_code=stage,
                  structured_data={"workflow": {"stage": stage}, "parties": {"customer": {"name": name}}, **document})
    db_session.add(order)
    db_session.commit()
    return order.id


def _ids(client, query):
    response = client.get(f"/erp/drawing-workbench?list=1&{query}")
    assert response.status_code == 200
    return {int(found) for found in ROW_ID.findall(response.get_data(as_text=True))}


@pytest.fixture
def seeded(app):
    me, other = make_user("김도면", team="DRAWING"), make_user("오도면", team="DRAWING")
    ids = {
        "mine": _order("내 주문", assignments={"drawing_assignee_user_ids": [me.id]}),
        "theirs": _order("남의 주문", assignments={"drawing_assignee_user_ids": [other.id]}),
        "name_only": _order("이름만 적힌 주문", drawing_assignees=["오도면"]),
        "none": _order("담당 없음"),
        "emptied": _order("담당을 뺀 주문", assignments={"drawing_assignee_user_ids": [], "drawing_assignees": []}, drawing_assignees=[]),
        "production": _order("생산 주문", stage="PRODUCTION"),
    }
    return me, ids


def test_drafter_sees_unassigned_orders_with_mine_only(client, seeded):
    me, ids = seeded
    login(client, me)
    assert _ids(client, "mine=1") == {ids["mine"], ids["none"], ids["emptied"]}
    client.set_cookie("erp_mine_only", "1")  # 머리의 사람 모양 단추
    assert _ids(client, "") == {ids["mine"], ids["none"], ids["emptied"]}


def test_mine_off_is_unchanged(client, seeded):
    me, ids = seeded
    login(client, me)
    assert _ids(client, "mine=0") == set(ids.values()) - {ids["production"]}


def test_other_teams_mine_only_is_unchanged(client, seeded):
    sales = make_user("박영업", team="SALES")
    login(client, sales)
    assert _ids(client, "mine=1") == set()


def test_production_count_leaves_out_unassigned(client, seeded):
    me, _ids_by_name = seeded
    login(client, me)
    assert _ids(client, "mine=1&status=PRODUCTION") == set()
