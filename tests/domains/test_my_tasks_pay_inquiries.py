"""'내 할 일'에 회계팀이 답할 시공비 문의가 보이는지. 이름은 모두 지어낸 것이다."""

from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.areas.my_tasks.service.access import answers_pay, has_orders, shown_to
from foms.services.installer_pay.inquiries import answer_inquiry
from models import InstallerPayInquiry, User
from tests.support.my_tasks_orders import board, make_seller, put_order
from tests.support.session_login import login_user
from tests.support.users import create_user


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_MY_TASKS", "1")


@pytest.fixture
def desk(app) -> User:
    return make_seller("desk", "시험회계", team="ACCOUNTING")


def _ask(minute: int, *, month: str = "2026-12", message: str = "자수가 더 있습니다", **line: object) -> int:
    """기사님이 물은 문의 하나."""
    asker = create_user(f"crew{minute}", "가상기사", role="STAFF", team="CONSTRUCTION")
    row = InstallerPayInquiry(
        month=month, worker_key="가상기사", user_id=asker.id, line_ref=line, reason="UNITS", message=message, status="OPEN",
        created_at=datetime.datetime(2026, 12, 23, 1, minute),
    )
    db_session.add(row)
    db_session.commit()
    return row.id


def test_accounting_sees_waiting_inquiries_first_come_first(desk) -> None:
    order = put_order(None, "CONSTRUCTION", name="가상손님")
    first = _ask(10, day="2026-12-09", order_id=order, item_name="붙박이장")
    later = _ask(30, month="2026-11", message="")
    data = board(desk)
    assert [row["id"] for row in data["pay_inquiries"]] == [first, later]
    assert data["counts"]["todo"] == 2
    top, whole_month = data["pay_inquiries"]
    assert (top["day"], top["customer"], top["item"], top["message"]) == ("2026-12-09", "가상손님", "붙박이장", "자수가 더 있습니다")
    assert top["came_at"].startswith("2026-12-23T10:10")
    assert top["reason"]
    assert (whole_month["month"], whole_month["day"], whole_month["customer"]) == ("2026-11", "", "")


def test_link_opens_the_very_inquiry(desk) -> None:
    number = _ask(10, day="2026-12-09")
    url = board(desk)["pay_inquiries"][0]["url"]
    assert url.startswith("/") and "ip_month=2026-12" in url and f"ip_ask={number}" in url and "ip_open=" in url


def test_answered_inquiry_is_gone(desk) -> None:
    number = _ask(10)
    answer_inquiry(db_session, inquiry_id=number, actor=desk, answer="고쳤습니다")
    db_session.commit()
    data = board(desk)
    assert data["pay_inquiries"] == [] and data["counts"]["todo"] == 0


def test_sales_never_sees_inquiries_but_admin_does(app) -> None:
    _ask(10)
    assert board(make_seller())["pay_inquiries"] == []
    assert len(board(make_seller("boss", "시험관리", role="ADMIN", team=None))["pay_inquiries"]) == 1


def test_accounting_has_no_orders_of_its_own(desk) -> None:
    put_order(make_seller(), "MEASURE", measured="2026-12-29")
    data = board(desk)
    assert data["schedule"] == [] and data["builds"] == [] and data["unowned"] == []


@pytest.mark.parametrize(("role", "team", "active", "answers", "orders"), [
    ("STAFF", "ACCOUNTING", True, True, False), ("MANAGER", "ACCOUNTING", True, True, False), ("ADMIN", None, True, True, True),
    ("STAFF", "SALES", True, False, True), ("STAFF", "CONSTRUCTION", True, False, False), ("STAFF", "ACCOUNTING", False, False, False),
])
def test_who_sees_the_drawer(app, role, team, active, answers, orders) -> None:
    user = make_seller("one", "아무개", role=role, team=team)
    user.is_active = active
    assert (answers_pay(user), has_orders(user), shown_to(user)) == (answers, orders, answers or orders)


def test_accounting_can_call_the_address(app, desk) -> None:
    _ask(10)
    client = app.test_client()
    login_user(client, desk)
    answer = client.get("/api/my-tasks")
    assert answer.status_code == 200 and len(answer.get_json()["data"]["pay_inquiries"]) == 1


def test_accounting_cannot_open_the_dialogs_of_an_order(app, desk) -> None:
    """회계팀에는 문의만 연다. 주문의 보내기 창과 고객컨펌 창은 전처럼 영업팀 것이다."""
    number = put_order(make_seller(), "CONFIRM")
    client = app.test_client()
    login_user(client, desk)
    assert client.get(f"/api/my-tasks/orders/{number}/dialogs").status_code == 403
