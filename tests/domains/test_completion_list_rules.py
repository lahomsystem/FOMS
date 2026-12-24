"""완료 목록이 지켜야 할 것: 남의 주문을 보여 주지 않고, 정한 건수만큼 읽고, 고를 사람 이름을 빠뜨리지 않는다.

이름 · 전화 · 주소는 모두 지어낸 것이다.
"""
from __future__ import annotations

import datetime

import pytest
from sqlalchemy import insert
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order, User
from tests.support import completion_paths as paths

URL = "/api/orders/completion"
INSTALLER, OTHER_INSTALLER = "시험기사가", "시험기사나"
SELLER, OTHER_SELLER = "시험담당가", "시험담당나"


def _user(username: str, name: str, *, role: str = "STAFF", team: str = "CONSTRUCTION") -> int:
    user = User(username=username, password=generate_password_hash("pw"), role=role, team=team, name=name)
    db_session.add(user)
    db_session.commit()
    return user.id


def _order(customer: str, installer: str, seller: str) -> int:
    today = get_today_kst().isoformat()
    order = Order(
        received_date="2026-01-01", customer_name=customer, phone="010-0000-0000", address="서울 어딘가 1",
        product="붙박이장", status="COMPLETED", manager_name=seller, is_erp_order=True, erp_construction_date=today,
        structured_data={
            "parties": {"customer": {"name": customer}, "manager": {"name": seller}},
            "shipment": {"construction_workers": [installer]},
            "schedule": {"construction": {"date": today}},
        },
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _many_orders(count: int, day: datetime.date) -> None:
    """시공일이 `day` 인 완료 주문을 한꺼번에 넣는다."""
    db_session.execute(insert(Order), [
        {"received_date": "2026-01-01", "customer_name": f"시험손님{number}", "phone": "010-0000-0000",
         "address": "서울 어딘가 1", "product": "붙박이장", "status": "COMPLETED", "is_erp_order": True,
         "erp_construction_date": day.isoformat(), "structured_data": {}}
        for number in range(count)
    ])
    db_session.commit()


def _answer(client, user_id: int, **asked) -> dict:
    with client.session_transaction() as session:
        session["user_id"] = user_id
    response = client.get(URL, query_string=asked)
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


@pytest.fixture
def two_orders(app):
    with app.app_context():
        yield _order("시험손님가", INSTALLER, SELLER), _order("시험손님나", OTHER_INSTALLER, OTHER_SELLER)


@pytest.mark.parametrize("asked", [{}, {"period": "recent"}, {"q": "시험손님"}, {"q": "ㅅㅎㅅㄴ"}, {"mine": "0"}])
def test_installer_without_a_name_sees_nothing(client, two_orders, asked):
    """이름이 비어 맡은 주문을 가릴 수 없는 사람에게는 이번 주 집 수까지 모두 비워 준다."""
    got = _answer(client, _user(" ", " "), **asked)
    assert (got["orders"], got["as_visits"], got["work_days"]) == ([], [], [])
    assert got["data"]["week"]["total"] == 0


@pytest.mark.parametrize("asked", [{}, {"period": "recent"}, {"q": "시험손님"}, {"q": "ㅅㅎㅅㄴ"}, {"mine": "0"}])
@pytest.mark.parametrize("name, team", [(INSTALLER, "CONSTRUCTION"), (SELLER, "SALES")])
def test_people_see_and_count_only_their_own_orders(client, two_orders, name, team, asked):
    own, others = two_orders
    viewer = _user("rules_viewer", name, team=team)
    got = _answer(client, viewer, **asked)
    assert [row["id"] for row in got["orders"]] == [own]
    assert got["data"]["week"]["total"] == 1
    assert _answer(client, viewer, focus_order=others, **asked)["orders"] == []


@pytest.mark.parametrize("picked", [{"worker": INSTALLER}, {"manager": SELLER}])
def test_picking_a_person_keeps_the_other_names_to_pick(client, two_orders, picked):
    got = _answer(client, _user("rules_admin", "시험관리자", role="ADMIN", team="CS"), **picked)
    assert [row["id"] for row in got["orders"]] == [two_orders[0]]
    assert got["data"]["options"] == {"workers": [INSTALLER, OTHER_INSTALLER], "managers": [SELLER, OTHER_SELLER]}


@pytest.mark.parametrize("period, days_ago, limit", [("", 1, 200), ("older", 90, 200), ("recent", 1, 1000)])
def test_list_reads_up_to_the_limit(app, period, days_ago, limit):
    """기간 없이 보거나 지난 것을 볼 때는 200건, 최근 한 달은 1,000건까지 새 것부터 읽는다."""
    with app.app_context():
        _many_orders(limit + 5, get_today_kst() - datetime.timedelta(days=days_ago))
        newest = [row[0] for row in db_session.query(Order.id).order_by(Order.id.desc()).limit(limit)]
        assert [order.id for order in paths._load_completion_orders(db_session, period=period)] == newest
