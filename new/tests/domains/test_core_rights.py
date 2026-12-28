"""주문을 볼 수 있는지 · 고칠 수 있는지 가리는 foms/core/rights.py 와 foms/core/scope 를 확인한다."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest
from flask import session

from db import db_session
from foms.core import rights
from models import Order, PartnerOrg, User

ME = {"name": "가람", "username": "garam"}

#: 이름표 → (주문의 담당자 칸, 문서, 그 사람을 담당으로 보는 범위)
ORDERS = {
    "담당자 칸": ("가람", {}, {"sales", "construction"}),
    "대표 담당": (None, {"parties": {"manager": {"name": "가람"}}}, {"sales", "construction"}),
    "여러 담당 가운데 하나": (None, {"parties": {"manager": {"names": ["나래", "가람"]}}}, {"sales", "construction"}),
    "지금 할 일의 주인": (None, {"workflow": {"current_quest": {"owner_person": "가람"}}}, {"sales", "construction"}),
    "영업 담당 번호": (None, {"assignments": {"sales_assignee_user_ids": ["ME"]}}, {"sales"}),
    "도면 담당 번호": (None, {"assignments": {"drawing_assignee_user_ids": ["ME"]}}, {"drawing"}),
    "도면 담당 이름": (None, {"assignments": {"drawing_assignees": [{"name": "가람"}]}}, {"drawing"}),
    "옛 도면 담당": (None, {"drawing_assignees": ["가람"]}, {"drawing"}),
    "시공자": (None, {"shipment": {"construction_workers": ["가람"]}}, {"construction"}),
    "본 시공자": (None, {"shipment": {"main_installers": ["가람"]}}, {"construction"}),
    "남의 주문": ("나래", {"shipment": {"construction_workers": ["나래"]}}, set()),
    "번호 앞자리만 같음": (None, {"assignments": {"sales_assignee_user_ids": ["ME0"], "drawing_assignee_user_ids": ["ME0"]}}, set()),
}
SCOPES = ("sales", "drawing", "construction")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("foms.services.erp_permissions", "foms.core.rights"),
        ("foms.services.auth.freelancer_lists", "foms.core.scope.freelancer_lists"),
        ("foms.services.common.erp_mine_filter", "foms.core.scope.mine"),
    ],
)
def test_old_names_still_point_here(old, new):
    assert importlib.import_module(old) is importlib.import_module(new)


def _person(**columns):
    person = User(password="x", is_active=True, **columns)
    db_session.add(person)
    db_session.flush()
    return person


def _with_number(value, number):
    """문서에 적어 둔 ``ME`` 를 실제 번호로 바꾼다. ``ME0`` 은 그 번호로 시작하는 다른 번호다."""
    if isinstance(value, dict):
        return {key: _with_number(inner, number) for key, inner in value.items()}
    if isinstance(value, list):
        return [_with_number(inner, number) for inner in value]
    return {"ME": number, "ME0": number * 10}.get(value, value) if isinstance(value, str) else value


def _order(manager_name, doc, **columns):
    order = Order(
        received_date="2026-10-07", customer_name="손님", phone="010-0000-0000", address="주소", product="붙박이장",
        status="MEASURE", is_erp_order=True, manager_name=manager_name, structured_data=doc, **columns,
    )
    db_session.add(order)
    db_session.flush()
    return order


def _picked(conds):
    return {row.id for row in db_session.query(Order.id).filter(rights.mine_membership_clause(conds))}


@pytest.mark.parametrize("scope", [*SCOPES, "all"])
def test_list_and_single_order_agree_on_whose_order_it_is(app, scope):
    """목록에서 고르는 조건과 주문 하나를 보고 가리는 함수가 같은 주문을 내 것으로 본다."""
    with app.app_context():
        me = _person(**ME, role="STAFF", team="SALES")
        orders = {label: _order(manager, _with_number(doc, me.id)) for label, (manager, doc, _) in ORDERS.items()}
        wanted = {label for label, (_, _, mine) in ORDERS.items() if (mine if scope == "all" else scope in mine)}

        assert {label for label, order in orders.items() if rights.is_order_related_to_user(order, me, scope=scope)} == wanted
        picked = _picked(rights.build_mine_sql_filter(me, scope=scope))
        assert {label for label, order in orders.items() if order.id in picked} == wanted


def test_admin_also_handles_the_branch_and_partner_orders(app):
    with app.app_context():
        partner = PartnerOrg(name="가상협력사")
        db_session.add(partner)
        db_session.flush()
        orders = {
            "지사": _order("양산지사", {}),
            "지사 문서": _order(None, {"parties": {"manager": {"name": "양산지사"}}}),
            "협력사": _order("나래", {}, partner_org_id=partner.id),
            "남의 주문": _order("나래", {}),
        }
        for role, wanted in (("ADMIN", {"지사", "지사 문서", "협력사"}), ("STAFF", set())):
            person = _person(name=f"사람{role}", username=f"user_{role}", role=role, team="SALES")
            picked = _picked(rights.build_mine_sql_filter(person, scope="sales"))
            assert {label for label, order in orders.items() if order.id in picked} == wanted
            assert {label for label, order in orders.items() if rights.is_order_related_to_user(order, person, scope="sales")} == wanted


def test_team_decides_the_scope_when_none_is_given(app):
    with app.app_context():
        for team, scope in (("DRAWING", "drawing"), ("CONSTRUCTION", "construction"), ("SALES", "sales")):
            person = _person(name=f"사람{team}", username=f"user_{team}", role="STAFF", team=team)
            orders = [
                _order(person.name, {}),
                _order(None, {"drawing_assignees": [person.name]}),
                _order(None, {"shipment": {"construction_workers": [person.name]}}),
            ]
            assert _picked(rights.build_mine_sql_filter(person)) == _picked(rights.build_mine_sql_filter(person, scope=scope))
            for order in orders:
                assert rights.is_order_related_to_user(order, person) == rights.is_order_related_to_user(order, person, scope=scope)


def test_unknown_database_kind_still_gives_conditions(monkeypatch):
    def broken():
        raise RuntimeError("연결 없음")

    monkeypatch.setattr(rights.db_session, "get_bind", broken, raising=False)
    assert rights._current_dialect_name() == ""


def _who(role, team, **more):
    return SimpleNamespace(role=role, team=team, **{"partner_org_id": None, "is_active": True, **more})


@pytest.mark.parametrize(
    ("person", "schedule", "shipment"),
    [
        (_who("ADMIN", None), True, True),
        (_who(" admin ", "PRODUCTION"), True, True),
        (_who("STAFF", "CS"), True, True),
        (_who("MANAGER", "SHIPMENT"), True, True),
        (_who("STAFF", "SALES"), True, False),
        (_who("STAFF", "DRAWING"), False, False),
        (_who("STAFF", "CONSTRUCTION"), False, False),
        (_who("STAFF", "PRODUCTION"), False, False),
        (_who("STAFF", None), False, False),
        (_who("VIEWER", "CS"), False, False),
        (_who("VIEWER", "SHIPMENT"), False, False),
        (_who("PARTNER", "CS", partner_org_id=3), False, False),
        (_who("ADMIN", None, partner_org_id=3), False, False),
        (_who("ADMIN", None, is_active=False), False, False),
        (_who("STAFF", "CS", is_active=False), False, False),
        (None, False, False),
    ],
)
def test_who_may_set_the_schedule_and_the_shipment(person, schedule, shipment):
    assert rights.can_edit_construction_schedule(person) is schedule
    assert rights.can_edit_shipment(person) is shipment


GATES = [
    (rights.erp_edit_required, {"CS", "SALES"}, "ERP Order 수정 권한이 없습니다. (관리자, 라홈팀, 하우드팀, 영업팀만 수정 가능)"),
    (rights.shipment_edit_required, {"CS", "SHIPMENT"}, "출고 수정 권한이 없습니다. (관리자, CS팀, 출고팀만 수정 가능)"),
    (rights.erp_construction_edit_required, {"CS", "SALES", "CONSTRUCTION"}, "시공 시작/완료 권한이 없습니다. (관리자, 라홈팀, 영업팀 또는 시공팀만 가능)"),
]


@pytest.mark.parametrize(("gate", "teams", "refusal"), GATES, ids=lambda value: getattr(value, "__name__", ""))
def test_save_requests_are_refused_without_the_right(app, gate, teams, refusal):
    """로그인하지 않으면 401, 권한이 없으면 까닭과 함께 403, 권한이 있으면 받은 값 그대로 들여보낸다."""

    @gate
    def save(order_id, *, memo):
        """저장한다."""
        return order_id, memo

    assert (save.__name__, save.__doc__) == ("save", "저장한다.")
    with app.app_context():
        numbers = {
            team: _person(name=f"사람{team}", username=f"user_{team}", role="STAFF", team=team).id
            for team in ("CS", "SALES", "SHIPMENT", "CONSTRUCTION", "DRAWING", "PRODUCTION")
        }
        admin = _person(name="관리", username="boss", role="ADMIN", team=None).id
        db_session.commit()

    for number in (None, 999_999):
        with app.test_request_context("/"):
            session["user_id"] = number
            answer, status = save(7, memo="글")
            assert (status, answer.get_json()) == (401, {"success": False, "message": "로그인이 필요합니다."})
    let_in = set()
    for team, number in [*numbers.items(), ("관리자", admin)]:
        with app.test_request_context("/"):
            session["user_id"] = number
            result = save(7, memo="글")
            if result == (7, "글"):
                let_in.add(team)
            else:
                answer, status = result
                assert (status, answer.get_json()) == (403, {"success": False, "message": refusal})
    assert let_in == teams | {"관리자"}
