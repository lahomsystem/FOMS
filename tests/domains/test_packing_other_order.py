"""다른 주문의 포장 줄은 서버도 받지 않는다. 이름은 모두 지어낸 값이다.

포장 창이 앞 주문의 줄을 그린 채 새 주문에 저장하던 결함(2027-01-01)에서 나왔다. '철물 · 기타'(hardware:1)나 제품 줄(item0_body)은 열쇠가
주문마다 같아서, 화면이 보고 누른 줄의 주문(order_id)도 함께 견준다. 되돌리면 실패: 남의 줄에 200 · 거절하면서 일부만 저장 · 기록이 남음.
"""
from __future__ import annotations

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.erp_display import get_today_kst
from models import Order, OrderEvent, User
from tests.support.session_login import login_user

URL = "/api/erp/shipment/packing/{}"
REFUSED = "저장하지 못했어요. 화면을 다시 열어 주세요."


@pytest.fixture(autouse=True)
def _crew(client) -> None:
    user = User(username="other-order", password=generate_password_hash("x"), role="STAFF", team="CONSTRUCTION", name="가짜시공", is_active=True)
    db_session.add(user)
    db_session.commit()
    login_user(client, user)


def _order(code: str, *, factories: bool) -> int:
    """`factories` 면 1공장 도면 하나와 2공장 도면 하나가 있는 주문, 아니면 1공장뿐인 주문."""
    sd: dict = {"workflow": {"stage": "CONSTRUCTION"}, "items": [{"product_name": "붙박이장"}]}
    if factories:
        sheets = [f"{code}-s{n}" for n in (1, 2)]
        sd["drawing_current_files"] = [{"key": f"orders/x/{sheet}.png", "filename": f"{sheet}.png", "sheet_id": sheet} for sheet in sheets]
        sd["drawing_wizard"] = {"sheets": [{"id": sheet, "name": sheet, "product_index": 0} for sheet in sheets]}
        sd["drawing_factory"] = {"sheets": {sheets[1]: 2}, "files": {}}
    today = get_today_kst().isoformat()
    order = Order(received_date=today, customer_name="가짜고객", phone="010-0000-0000", address="가짜시", product="붙박이장", status="CONSTRUCTION",
                  scheduled_date=today, is_erp_order=True, erp_stage_code="CONSTRUCTION", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _left(oid: int) -> tuple:
    db_session.remove()
    return db_session.get(Order, oid).structured_data.get("shipment"), db_session.query(OrderEvent).filter_by(order_id=oid).count()


def _refused(answer) -> bool:
    body = answer.get_json()
    return (answer.status_code, body["success"], body["error"], body["code"]) == (409, False, REFUSED, "PACKING_ROW_NOT_HERE")


@pytest.mark.parametrize("factories,shared", [(True, "hardware:1"), (False, "item0_body")])
def test_rows_drawn_from_another_order_are_refused(client, factories, shared):
    """열쇠가 이 주문에도 있는 줄이라도, 다른 주문의 줄을 보고 눌렀으면 아무것도 쓰지 않는다."""
    mine, other = _order("a", factories=factories), _order("b", factories=factories)
    for change in ({"updates": [{"key": shared, "checked": True}]}, {"updates": [{"key": shared, "issue": "short"}]},
                   {"add": {"label": "상판", "qty": 1, "factory": 1}}, {"loaded": 1}, {"departed": True}):
        for rows_of in (other, str(other)):
            assert _refused(client.post(URL.format(mine), json={"order_id": rows_of, **change})), change
    assert _left(mine) == (None, 0)


@pytest.mark.parametrize("factories,shared", [(True, "hardware:1"), (False, "item0_body")])
def test_own_rows_are_saved_with_or_without_order_id(client, factories, shared):
    """배포 전에 연 화면은 order_id 를 보내지 않는다. 그 저장은 그대로 받는다."""
    mine = _order("a", factories=factories)
    for rows_of in ({"order_id": mine}, {"order_id": str(mine)}, {"order_id": None}, {}):
        answer = client.post(URL.format(mine), json={**rows_of, "updates": [{"key": shared, "checked": True}]})
        assert answer.status_code == 200
        assert [row["checked"] for row in answer.get_json()["data"]["items"] if row["key"] == shared] == [True]


@pytest.mark.parametrize("factories,shared,foreign", [(True, "hardware:1", "sheet:b-s1"), (False, "item0_body", "item7_body")])
def test_row_not_in_this_order_refuses_the_whole_save(client, factories, shared, foreign):
    """이 주문의 목록에 없는 열쇠가 섞이면 함께 보낸 줄도 쓰지 않는다."""
    mine = _order("a", factories=factories)
    answer = client.post(URL.format(mine), json={"updates": [{"key": shared, "checked": True}, {"key": foreign, "checked": True}]})
    assert _refused(answer)
    assert _left(mine) == (None, 0)
