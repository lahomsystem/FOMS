"""영업 쪽 판정(``is_sales_side``)과 고객컨펌 판정에 배정 번호를 미리 넘기는 길."""
from __future__ import annotations

from functools import partial

from db import db_session
from foms.services.drawing import receipt_authz
from foms.services.drawing.sales_side_rights import is_sales_side
from foms.services.orders.assignment import active_assignee_ids
from foms.services.orders.order_create import create_order
from models import Order
from tests.support.users import create_user

_make_user = partial(create_user, password="pass", role="STAFF", team="SALES")


def _order(owner, *, manager_name: str) -> Order:
    order = create_order(
        db_session, actor_user_id=owner.id, owner_user_id=owner.id,
        order_fields=dict(received_date="2026-09-20", customer_name="판정 고객", phone="010-0000-0000",
                          address="서울", product="붙박이장", status="DRAWING"),
        structured_data={"workflow": {"stage": "DRAWING"}, "drawing_status": "TRANSFERRED",
                         "parties": {"manager": {"name": manager_name}}},
        is_erp_order=True,
    )
    db_session.commit()
    return order


def _people():
    return {
        "admin": _make_user("sr_admin", role="ADMIN", team="CS"),
        "owner": _make_user("sr_owner", name="담당영업"),
        "other": _make_user("sr_other", name="다른영업"),
        "drawing": _make_user("sr_drawing", team="DRAWING", name="도면담당"),
    }


def test_sales_side_by_person(app):
    people = _people()
    order = _order(people["owner"], manager_name="담당영업")
    sd = order.structured_data
    got = {name: is_sales_side(user, order, sd) for name, user in people.items()}
    assert got == {"admin": True, "owner": True, "other": False, "drawing": False}
    assert is_sales_side(None, order, sd) is False


def test_drawing_team_is_not_sales_side_even_as_manager(app):
    people = _people()
    order = _order(people["owner"], manager_name="도면담당")
    assert is_sales_side(people["drawing"], order, order.structured_data) is False


def test_passed_assignee_ids_give_same_result_without_lookup(app, monkeypatch):
    people = _people()
    order = _order(people["owner"], manager_name="담당영업")
    sd = order.structured_data

    def _judge(user, **kwargs):
        return receipt_authz.can_confirm_drawing_receipt(db_session, order, user, sd, **kwargs)

    looked_up = {name: _judge(user) for name, user in people.items()}
    assert looked_up == {"admin": True, "owner": True, "other": False, "drawing": True}
    ids = active_assignee_ids(db_session, order.id, "SALES")
    assert people["owner"].id in ids

    def _no_lookup(*args, **kwargs):
        raise AssertionError("배정 번호를 넘겼는데 다시 조회했다")

    monkeypatch.setattr(receipt_authz, "active_assignee_ids", _no_lookup)
    assert {name: _judge(user, sales_assignee_ids=ids) for name, user in people.items()} == looked_up
    # 빈 값을 넘기면 '배정 없음'으로 보고 이름 대조로 넘어간다.
    assert _judge(people["owner"], sales_assignee_ids=set()) is True
    assert _judge(people["other"], sales_assignee_ids=set()) is False
    assert _judge(people["other"], sales_assignee_ids={people["other"].id}) is True
