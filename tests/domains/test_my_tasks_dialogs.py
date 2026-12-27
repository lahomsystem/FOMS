"""영업 '내 할 일'에서 여는 보내기 창 · 고객컨펌 창(`GET /api/my-tasks/orders/<번호>/dialogs`)."""

from __future__ import annotations

import datetime

import pytest
from bs4 import BeautifulSoup

from db import db_session
from foms.services.erp_sync_columns import sync_erp_flat_columns
from models import Order, OrderEvent, PartnerOrg
from tests.security.test_freelancer_order_scope import _freelancer
from tests.support.session_login import login_user
from tests.support.users import create_user

SEND, OK = "#dwCustomerSendModal", "#dwCustomerOkModal"
NOT_HERE = ("#dwHandoverModal", "#dwRevisionEditModal", "#dwCancelWarnModal")
_FILES = [{"key": "orders/1/drawing/plan-1.png", "filename": "plan-1.png"},
          {"key": "orders/1/drawing/plan-2.pdf", "filename": "plan-2.pdf"}]
_FIRST, _ASKED, _SECOND = "2026-12-20 01:00:00", "2026-12-21 01:00:00", "2026-12-22 01:00:00"


def _sent_over(at: str) -> dict:
    return {"action": "TRANSFER", "by_user_name": "가상도면", "at": at, "transferred_at": at, "files": []}


def _order(manager: str, *, status: str = "TRANSFERRED", files=None, history=None, **more) -> int:
    doc = {
        "parties": {"customer": {"name": "가상고객", "phone": "010-0000-0022"}, "manager": {"name": manager}},
        "workflow": {"stage": "DRAWING"},
        "items": [{"product_name": "가상 붙박이장", "price": 1_000_000}],
        "drawing_status": status,
        "drawing_current_files": _FILES if files is None else files,
        "drawing_transfer_history": history or [_sent_over(_FIRST)],
        **more,
    }
    order = Order(received_date="2026-12-01", customer_name="가상고객", phone="010-0000-0022", address="가상시",
                  product="가상 붙박이장", status="DRAWING", is_erp_order=True, structured_data=doc)
    sync_erp_flat_columns(order, doc)
    db_session.add(order)
    db_session.commit()
    return order.id


@pytest.fixture
def seller(app, client, monkeypatch):
    """영업 한 사람으로 들어와 있는 상태."""
    monkeypatch.setenv("FOMS_MY_TASKS", "1")
    user = create_user("mtd_seller", "가상영업", role="STAFF", team="SALES")
    login_user(client, user)
    return user


def _get(client, order_id: int):
    return client.get(f"/api/my-tasks/orders/{order_id}/dialogs")


def _dialogs(client, order_id: int) -> BeautifulSoup:
    answer = _get(client, order_id)
    assert answer.status_code == 200, answer.get_data(as_text=True)[:500]
    return BeautifulSoup(answer.get_json()["data"]["html"], "html.parser")


def _refusal(client, order_id: int) -> tuple[int, str]:
    answer = _get(client, order_id)
    assert answer.headers["Cache-Control"] == "private, no-store"
    return answer.status_code, answer.get_json()["error"]


def test_my_order_gets_both_dialogs(client, seller):
    order_id = _order(seller.name)
    page = _dialogs(client, order_id)
    send, confirm = page.select_one(SEND), page.select_one(OK)
    assert send["data-order-id"] == confirm["data-order-id"] == str(order_id)
    assert (send["data-round"], send["data-round-label"]) == ("1", "1차")
    assert send["data-customer-name"] == "가상고객"
    assert (send["data-has-phone"], send["data-phone-masked"]) == ("true", "010****0022")
    assert (send["data-sent-this-round"], confirm["data-mode"]) == ("false", "no_customer")
    assert "010-0000-0022" not in str(page) and "01000000022" not in str(page)
    assert [page.select(name) for name in NOT_HERE] == [[], [], []]
    assert _get(client, order_id).headers["Cache-Control"] == "private, no-store"


def test_no_file_means_no_send_dialog(client, seller):
    page = _dialogs(client, _order(seller.name, files=[]))
    assert page.select_one(SEND) is None
    assert page.select_one(OK) is not None


def test_person_without_the_right_gets_no_dialog(client, seller):
    """담당자 이름은 나인데 영업 담당으로 지정된 사람은 따로 있는 주문이다."""
    other = create_user("mtd_other", "다른영업", role="STAFF", team="SALES")
    page = _dialogs(client, _order(seller.name, assignments={"sales_assignee_user_ids": [other.id]}))
    assert page.select(".modal") == []


def test_admin_sees_no_dialog_of_other_work(client, seller):
    """관리자는 넘기기 · 요청 고치기 · 전달 취소까지 할 수 있지만 여기서는 두 창만 연다."""
    order_id = _order("가상관리자")
    login_user(client, create_user("mtd_admin", "가상관리자", role="ADMIN"))
    assert [f"#{modal['id']}" for modal in _dialogs(client, order_id).select(".modal")] == [SEND, OK]


@pytest.mark.parametrize("missing", [False, True])
def test_order_that_is_not_mine_is_not_found(client, seller, missing):
    order_id = 999_999 if missing else _order("다른영업")
    assert _refusal(client, order_id) == (404, "주문을 찾을 수 없습니다.")


@pytest.mark.parametrize("status", ["CONFIRMED", "RETURNED"])
def test_order_no_longer_waiting_is_refused(client, seller, status):
    order_id = _order(seller.name, status=status)
    assert _refusal(client, order_id) == (409, "이미 처리된 도면입니다. 목록을 다시 불러왔습니다.")


def test_other_teams_are_refused(client, seller):
    order_id = _order(seller.name)
    login_user(client, create_user("mtd_drawer", role="STAFF", team="DRAWING"))
    assert _refusal(client, order_id) == (403, "영업 담당자만 볼 수 있습니다.")
    org = PartnerOrg(name="가상협력사")
    db_session.add(org)
    db_session.commit()
    login_user(client, create_user("mtd_partner", role="PARTNER", partner_org_id=org.id))
    assert _get(client, order_id).status_code == 403


def test_switched_off_looks_like_no_address(client, seller, monkeypatch):
    order_id = _order(seller.name)
    monkeypatch.setenv("FOMS_MY_TASKS", "0")
    assert _refusal(client, order_id) == (404, "찾을 수 없습니다.")


def _one_line(element) -> str:
    """화면 전체를 내보낼 때는 줄 앞 빈칸을 지우므로 빈칸 수는 견주지 않는다."""
    assert element is not None
    return " ".join(str(element).split())


def _mark_sent(order_id: int) -> None:
    db_session.add(OrderEvent(order_id=order_id, event_type="SHARE_ALIMTALK",
                              payload={"share_id": 999001, "kind": "drawing", "status": "sent"},
                              created_at=datetime.datetime(2026, 12, 22, 2, 0)))
    db_session.commit()


@pytest.mark.parametrize("case", ["first", "second", "sent", "no_name"])
def test_dialogs_match_the_drawing_workbench(client, seller, case):
    """같은 주문이면 도면 작업실에서 여는 창과 글자 하나까지 같다(빈칸 수만 빼고)."""
    again = [_sent_over(_FIRST), {"action": "REQUEST_REVISION", "at": _ASKED, "note": "문짝 폭"}, _sent_over(_SECOND)]
    more = {"parties": {"manager": {"name": seller.name}}} if case == "no_name" else {}
    order_id = _order(seller.name, history=None if case == "first" else again, **more)
    if case == "sent":
        _mark_sent(order_id)
    here = _dialogs(client, order_id)
    answer = client.get(f"/erp/drawing-workbench/{order_id}")
    assert answer.status_code == 200
    there = BeautifulSoup(answer.get_data(as_text=True), "html.parser")
    assert here.select_one(SEND)["data-sent-this-round"] == ("true" if case == "sent" else "false")
    for name in (SEND, OK):
        assert _one_line(here.select_one(name)) == _one_line(there.select_one(name))


_AS_DONE = {"workflow": {"stage": "COMPLETED"}, "as_drawing_status": "TRANSFERRED",
            "as_drawing": {"current_round_id": "r1", "rounds": [
                {"round_id": "r1", "status": "TRANSFERRED", "files": _FILES, "history": []}]}}


@pytest.fixture
def freelancer(client, seller):
    """켜진 프리랜서 영업으로 바꿔 들어온다. 계정 이름과 주문에 적는 담당 이름이 같다."""
    user = _freelancer()
    user.name = user.match_name
    db_session.commit()
    login_user(client, user)
    return user


def test_freelancer_opens_only_own_order(client, seller, freelancer):
    mine, others = _order(freelancer.match_name), _order(seller.name)
    assert [f"#{modal['id']}" for modal in _dialogs(client, mine).select(".modal")] == [SEND, OK]
    assert _get(client, others).status_code == 404
    assert client.get("/api/my-tasks").status_code == 200


def test_freelancer_whose_account_name_differs_gets_no_dialog(client, freelancer):
    """담당 이름으로 내 주문이 되지만 컨펌 권한은 계정 이름으로 본다. 도면 작업실에도 창이 없다."""
    order_id = _order(freelancer.match_name)
    freelancer.name = "다른계정이름"
    db_session.commit()
    assert _dialogs(client, order_id).select(".modal") == []
    workbench = client.get(f"/erp/drawing-workbench/{order_id}")
    assert workbench.status_code == 200
    page = BeautifulSoup(workbench.get_data(as_text=True), "html.parser")
    assert [page.select(name) for name in (SEND, OK)] == [[], []]


@pytest.mark.parametrize("command, body, status", [
    ("confirm", {}, "CONFIRMED"), ("request-revision", {"reason": "문짝 폭"}, "RETURNED")])
def test_freelancer_answers_only_own_as_drawing(client, seller, freelancer, command, body, status):
    mine, others = (_order(name, **_AS_DONE) for name in (freelancer.match_name, seller.name))
    for order_id, code in ((others, 404), (mine, 200)):
        address = f"/api/orders/{order_id}/drawing/as"
        assert client.get(address).status_code == code
        assert client.post(f"{address}/{command}", json=body).status_code == code
    db_session.expire_all()
    saved = [db_session.get(Order, order_id).structured_data["as_drawing"]["rounds"][0]["status"]
             for order_id in (mine, others)]
    assert saved == [status, "TRANSFERRED"]


@pytest.mark.parametrize("command", ["start", "request", "transfer", "cancel", "files"])
def test_freelancer_cannot_do_the_drawing_team_work(client, freelancer, command):
    order_id = _order(freelancer.match_name, **_AS_DONE)
    assert client.post(f"/api/orders/{order_id}/drawing/as/{command}", json={}).status_code == 403
