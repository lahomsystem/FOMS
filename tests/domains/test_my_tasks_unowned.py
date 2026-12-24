"""영업 '내 할 일'의 담당 없는 주문 — 관리자에게만, 누구의 목록에도 안 나오는 주문을 하나도 빠뜨리지 않고 보인다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.my_tasks.queries.mine import my_orders, unbuilt_orders
from foms.areas.my_tasks.schemas import Unowned
from foms.areas.my_tasks.service.unowned import unowned
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import OrderAssignment, OrderFreelancerLink, User
from tests.support.my_tasks_orders import NOW, make_seller, opened_as, put_order, recent


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch):
    monkeypatch.setenv("FOMS_MY_TASKS", "1")


@pytest.fixture
def boss(app) -> User:
    return make_seller("boss", "시험관리자", role="ADMIN", team=None)


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _rows(user: User) -> list[Unowned]:
    db_session.expire_all()
    return unowned(db_session, user, NOW.date())


def _numbers(user: User) -> list[int]:
    return [row["id"] for row in _rows(user)]


def _manager(name: str, *others: str, customer: str = "가상손님") -> dict[str, Any]:
    manager: dict[str, Any] = {"name": name}
    if others:
        manager["names"] = [name, *others]
    return {"parties": {"customer": {"name": customer, "phone": "010-0000-0000"}, "manager": manager}}


def _put(name: str, *others: str, stage: str = "DRAWING", built: str | None = None, **doc: Any) -> int:
    columns = {"manager_name": name or None}
    return put_order(None, stage, built=built, columns=columns, **{**_manager(name, *others), **doc})


def test_담당이_비었거나_아무와도_안_맞는_주문만_관리자에게_보인다(boss, seller):
    put_order(seller, "DRAWING")
    empty, stranger = _put(""), _put("그만둔직원")
    assert _numbers(seller) == []
    assert sorted(_numbers(boss)) == [empty, stranger]
    assert {row["id"]: row["manager"] for row in _rows(boss)} == {empty: "", stranger: "그만둔직원"}


def test_시공일이_지난_것_다가오는_것_미정_차례다(boss):
    undated = _put("")
    later, sooner = _put("", built="2027-01-05"), _put("", built="2026-12-28")
    old, recent_one = _put("", built="2026-12-01"), _put("", built="2026-12-22")
    both = _put("", built="2026-12-10,2026-12-30")
    assert [(row["id"], row["due"]) for row in _rows(boss)] == [
        (recent_one, "2026-12-22"), (old, "2026-12-01"), (sooner, "2026-12-28"), (both, "2026-12-30"),
        (later, "2027-01-05"), (undated, ""),
    ]


@pytest.mark.parametrize("stage", ["CS", "COMPLETED", "AS_RECEIVED"])
def test_시공이_끝난_주문은_안_나온다(boss, stage):
    put_order(None, stage, stage_at=recent(), columns={"manager_name": None}, **_manager(""))
    assert _numbers(boss) == []


def test_AS_만_받고_끝난_주문은_안_나온다(boss):
    _put("", stage="RECEIVED", **opened_as(state="COMPLETED"))
    open_one = _put("", stage="RECEIVED", **opened_as())
    assert _numbers(boss) == [open_one]


def test_쉬는_계정이나_다른_팀의_이름은_담당으로_안_친다(boss):
    make_seller("rest", "쉬는영업", is_active=False)
    make_seller("cs", "상담직원", team="CS")
    make_seller("measure", "실측직원", team="MEASURE")
    rest, helped = _put("쉬는영업"), _put("상담직원")
    _put("실측직원")
    assert sorted(_numbers(boss)) == [rest, helped]


def _freelancer() -> User:
    user = make_seller("free", "가상프리랜서")
    save_freelancer(
        db_session, user.id,
        {"match_name": "가상프리랜서", "start_month": "2020-01", "tax_type": "NONE", "active": True},
        base_version=load_settings(db_session)[0], actor_user_id=None,
    )
    return user


def test_누군가의_목록에_나오는_주문을_뺀_나머지와_꼭_같다(boss, seller):
    """담당을 적는 꼴마다 '내 주문' 판정과 견준다. 한쪽만 바뀌면 빠지는 주문이 생긴다."""
    other, free = make_seller("Other", "다른영업"), _freelancer()
    names = ["", "시험영업", " 시험영업", "SELLER", "other", "없는직원", "시험영업, 다른영업", "없는직원/다른영업", "양산지사",
             "가상프리랜서", "시험관리자"]
    made = [_put(name, stage=stage) for name in names for stage in ("RECEIVED", "실측", "CONSTRUCTION")]
    made += [_put("없는직원", "다른영업"), _put("없는직원", "또없는직원")]
    made += [_put("", workflow={"stage": "DRAWING", "current_quest": {"owner_person": who}}) for who in ("시험영업", "남")]
    made += [_put("", assignments={"sales_assignee_user_ids": ids}) for ids in ([seller.id], [free.id], [99999], [])]
    made += [_put("", parties={"customer": {"name": "가상손님"}, "manager": "시험영업"})]
    for user in (other, free):
        for source in ("TEAM_REPLACE", "INITIAL_OWNER"):
            made.append(_put(""))
            db_session.add(OrderAssignment(order_id=made[-1], user_id=user.id, domain="SALES", source=source,
                                           active=True, assigned_by_user_id=user.id))
        made.append(_put(""))
        db_session.add(OrderFreelancerLink(order_id=made[-1], user_id=user.id, relation="MANAGER_PRIMARY"))
    db_session.commit()

    seen = {one.id for user in (boss, seller, other, free) for one in my_orders(db_session, user)}
    assert {one.id for one in unbuilt_orders(db_session)} == set(made)
    assert set(_numbers(boss)) == set(made) - seen
    assert seen and set(made) - seen


def test_목록이_늘어도_조회_수는_그대로다(boss, seller):
    from sqlalchemy import event

    def count() -> int:
        db_session.expire_all()
        sent: list[str] = []
        engine = db_session.get_bind()
        note = lambda conn, cursor, statement, *_: sent.append(statement)  # noqa: E731
        event.listen(engine, "before_cursor_execute", note)
        try:
            unowned(db_session, boss, NOW.date())
        finally:
            event.remove(engine, "before_cursor_execute", note)
        return len(sent)

    _put("", built="2026-12-28")
    few = count()
    for _ in range(10):
        _put("없는직원", built="2026-12-28")
    assert count() == few <= 10
