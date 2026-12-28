"""본 시공자 칸(shipment.main_installers) — AS 접수가 시공자 칸을 비워도 본 시공 기사의 내 주문 · 완료 탭에 남는다.

설계서 docs/specs/2026-12-15-as-main-installer-and-as-pay_SPEC.md §2.2. 사장님 말씀: "시공자가 as 접수를 해도
완료 탭에서도 보여 줘야 돼".
"""
from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import or_
from werkzeug.security import generate_password_hash

import foms.services.erp_permissions as erp_permissions
from db import db_session
from tests.support import construction_home_paths as home_code
from foms.services.cs import completion_feed as feed
from models import Order, User

WORKER = "민경덕"


def _order(name: str, *, workers: list, main: list | None, status: str = "COMPLETED") -> Order:
    shipment: dict = {"construction_workers": workers}
    if main is not None:
        shipment["main_installers"] = main
    return Order(
        received_date="2026-12-01",
        customer_name=name,
        phone="010-1111-2222",
        address="서울",
        product="주방장",
        status=status,
        is_erp_order=True,
        structured_data={"parties": {"customer": {"name": name}, "manager": {"name": "망고"}}, "shipment": shipment},
    )


def _user(*, username: str = "mkd", name: str = WORKER) -> User:
    user = User(
        username=username, password=generate_password_hash("pw"), name=name,
        role="USER", team="CONSTRUCTION", is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    return user


def test_mine_sql_catches_main_installer_when_worker_cell_is_empty(app) -> None:
    user = _user()
    as_order = _order("AS 접수 집", workers=[], main=[WORKER])
    old_order = _order("옛 AS 집", workers=[], main=None)
    other_order = _order("남의 집", workers=["다른시공"], main=["다른시공"])
    db_session.add_all([as_order, old_order, other_order])
    db_session.commit()
    ids = [as_order.id, old_order.id, other_order.id]

    conds = erp_permissions.build_mine_sql_filter(user)
    rows = db_session.query(Order.id).filter(Order.id.in_(ids)).filter(or_(*conds)).all()
    assert [row.id for row in rows] == [as_order.id]

    clause = erp_permissions.mine_membership_clause(conds)
    rows = db_session.query(Order.id).filter(Order.id.in_(ids)).filter(clause).all()
    assert [row.id for row in rows] == [as_order.id]


def test_mine_sql_main_installer_condition_is_scoped_to_construction_and_all(app) -> None:
    user = _user()
    sales_conds = erp_permissions.build_mine_sql_filter(user, scope="sales")
    drawing_conds = erp_permissions.build_mine_sql_filter(user, scope="drawing")
    order = _order("AS 접수 집", workers=[], main=[WORKER])
    db_session.add(order)
    db_session.commit()
    for conds in (sales_conds, drawing_conds):
        assert not db_session.query(Order.id).filter(Order.id == order.id).filter(or_(*conds)).all()


def test_python_judgement_catches_main_installer_only_when_listed() -> None:
    user = SimpleNamespace(id=41, name=WORKER, username="mkd", team="CONSTRUCTION", role="USER")

    def related(shipment: dict) -> bool:
        order = SimpleNamespace(manager_name="망고", structured_data={"shipment": shipment})
        return erp_permissions.is_order_related_to_user(order, user, scope="construction")

    assert related({"construction_workers": [], "main_installers": [WORKER]})
    assert related({"construction_workers": ["AS 기사"], "main_installers": [WORKER]})
    assert not related({"construction_workers": [], "main_installers": ["다른시공"]})
    assert not related({"construction_workers": []})  # 본 시공자 칸이 없는 주문은 지금 그대로
    assert related({"construction_workers": [WORKER]})


def test_completion_rows_show_main_installer_name() -> None:
    assert feed.worker_names({"shipment": {"construction_workers": [], "main_installers": [WORKER]}}) == [WORKER]
    # AS 담당이 시공자 칸에 있어도 완료 탭 기사 이름은 본 시공자.
    assert feed.worker_names({"shipment": {"construction_workers": ["AS 기사"], "main_installers": [WORKER]}}) == [WORKER]
    # 본 시공자 칸이 없는 주문은 지금 그대로(목록 · 쉼표 글 둘 다).
    assert feed.worker_names({"shipment": {"construction_workers": ["가", "나", "가"]}}) == ["가", "나"]
    assert feed.worker_names({"shipment": {"construction_workers": "가, 나"}}) == ["가", "나"]
    assert feed.worker_names({"shipment": {"construction_workers": []}}) == []
    rows = [{"workers": feed.worker_names({"shipment": {"main_installers": [WORKER]}})}, {"workers": ["다른시공"]}]
    assert feed.filter_by_people(rows, worker=WORKER) == [rows[0]]
    assert feed.people_options(rows)["workers"] == sorted([WORKER, "다른시공"])


def test_week_summary_counts_main_installer_by_name(app) -> None:
    order = _order("이번 주 AS 집", workers=[], main=[WORKER], status="AS_RECEIVED")
    order.erp_construction_date = "2026-12-15"
    db_session.add(order)
    db_session.commit()
    import datetime

    today = datetime.date(2026, 12, 15)
    scoped = db_session.query(Order).filter(Order.id == order.id)
    assert feed.week_summary(scoped, today, worker=WORKER)["total"] == 1
    assert feed.week_summary(scoped, today, worker="다른시공")["total"] == 0


def test_completion_api_lists_main_installer_order(client) -> None:
    _user()
    main_order = _order("AS 접수 완료 집", workers=[], main=[WORKER])
    old_order = _order("옛 AS 완료 집", workers=[], main=None)
    other_order = _order("남의 완료 집", workers=["다른시공"], main=["다른시공"])
    db_session.add_all([main_order, old_order, other_order])
    db_session.commit()
    ids = (main_order.id, old_order.id, other_order.id)
    assert client.post("/login", data={"username": "mkd", "password": "pw"}).status_code == 302

    payload = client.get("/api/orders/completion").get_json()

    assert payload["success"] is True
    listed = {row["id"]: row for row in payload["orders"]}
    assert ids[0] in listed and ids[1] not in listed and ids[2] not in listed
    assert listed[ids[0]]["workers"] == [WORKER]


def test_tablet_worker_pick_condition_includes_main_installer(app) -> None:
    as_order = _order("AS 접수 집", workers=[], main=[WORKER], status="IN_CONSTRUCTION")
    now_order = _order("지금 시공 집", workers=[WORKER], main=None, status="IN_CONSTRUCTION")
    other_order = _order("남의 집", workers=["다른시공"], main=["다른시공"], status="IN_CONSTRUCTION")
    db_session.add_all([as_order, now_order, other_order])
    db_session.commit()
    ids = [as_order.id, now_order.id, other_order.id]

    conds = home_code.scope_conditions(user=None, mine_only=False, partner_org="", worker=WORKER)
    worker_cond = conds[-1]  # 마지막 조건 = 시공자 고르기
    rows = db_session.query(Order.id).filter(Order.id.in_(ids)).filter(worker_cond).order_by(Order.id).all()
    assert [row.id for row in rows] == sorted([as_order.id, now_order.id])
