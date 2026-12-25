"""담당 저절로 정하기와 연결 줄에 옮겨 적는 값이 옛 코드와 같은지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.areas.naver.service.constants import OWNER_USERNAME
from models import Order, OrderAssignment, User
from tests.areas.naver.samples import snapshot
from tests.support.naver_twin import DB, Twin, same_answer


PARTIES: dict[str, Any] = {"parties": {"manager": {"name": "하나뿐"}}}


def _user(twin: Twin, username: str, name: str, *, active: bool = True) -> int:
    user = User(username=username, password="x", name=name, role="STAFF", team="SALES", is_active=active)
    twin.session.add(user)
    twin.session.commit()
    return user.id


def _owned_order(twin: Twin, owner: int | None, *, active: bool = True, domain: str = "SALES") -> int:
    made = Order(received_date="2026-09-01", customer_name="김보기", phone="010-0000-0001", address="서울시 강남구",
                 product="붙박이장", status="RECEIVED", structured_data={})
    twin.session.add(made)
    twin.session.flush()
    if owner is not None:
        twin.session.add(OrderAssignment(order_id=made.id, domain=domain, user_id=owner, source="INITIAL_OWNER",
                                         active=active, assigned_by_user_id=owner))
    twin.session.commit()
    return made.id


@pytest.fixture
def staff(pg_twin) -> dict[str, int]:
    """담당 미정 계정, 이름이 하나뿐인 사람, 이름이 겹치는 두 사람, 그만둔 사람."""
    _user(pg_twin, "same1", "겹친이름")
    _user(pg_twin, "same2", "겹친이름")
    _user(pg_twin, "left", "그만둔이", active=False)
    return {"holdbox": _user(pg_twin, OWNER_USERNAME, "담당 미정"), "person": _user(pg_twin, "one", "하나뿐")}


@pytest.mark.parametrize("name, moved", [
    ("하나뿐", True), ("  하나뿐 ", True), ("겹친이름", False), ("그만둔이", False), ("없는 이름", False),
    ("담당 미정", False), ("", False), (None, False), (7, False),
])
def test_이름의_주인이_한_명일_때만_담당을_옮긴다(pg_twin, staff, name, moved) -> None:
    target = _owned_order(pg_twin, staff["holdbox"])
    seen = pg_twin.same("auto_assign:auto_assign_sales_owner_from_manager", DB, order_id=target,
                     structured_data={"parties": {"manager": {"name": name}}}, actor_user_id=None)
    assert bool(seen.db) is moved


@pytest.mark.parametrize("document", [None, {}, {"parties": None}, {"parties": {"manager": "깨짐"}}, "글자"])
def test_담당자_칸이_없거나_깨져도_같다(pg_twin, staff, document) -> None:
    target = _owned_order(pg_twin, staff["holdbox"])
    seen = pg_twin.same("auto_assign:auto_assign_sales_owner_from_manager", DB, order_id=target,
                     structured_data=document, actor_user_id=None)
    assert not seen.db


@pytest.mark.parametrize("owner, more", [
    ("person", {}), (None, {}), ("holdbox", {"active": False}), ("holdbox", {"domain": "DRAWING"}),
], ids=["사람이 담당", "담당 없음", "끝난 담당", "다른 분야 담당"])
def test_담당_미정이_아니면_건드리지_않는다(pg_twin, staff, owner, more) -> None:
    _user(pg_twin, "two", "둘째사람")
    target = _owned_order(pg_twin, staff.get(owner), **more)
    seen = pg_twin.same("auto_assign:auto_assign_sales_owner_from_manager", DB, order_id=target,
                     structured_data={"parties": {"manager": {"name": "둘째사람"}}}, actor_user_id=None)
    assert not seen.db


def test_저장한_사람을_배정한_사람으로_적는다(pg_twin, staff) -> None:
    target = _owned_order(pg_twin, staff["holdbox"])
    seen = pg_twin.same("auto_assign:auto_assign_sales_owner_from_manager", DB, order_id=target,
                        structured_data=PARTIES, actor_user_id=staff["holdbox"])
    assert seen.db


def test_배정이_실패해도_오류를_내지_않는다(pg_twin, staff) -> None:
    called: list[int] = []

    def broken(*_args: Any, **_more: Any) -> None:
        called.append(1)
        raise RuntimeError("일부러 낸 오류")

    pg_twin.swap("foms.services.orders.assignment:replace_sales_owner_in_tx", broken)
    target = _owned_order(pg_twin, staff["holdbox"])
    seen = pg_twin.same("auto_assign:auto_assign_sales_owner_from_manager", DB, order_id=target,
                        structured_data=PARTIES, actor_user_id=None)
    assert not seen.db
    assert len(called) == 2, "옛 코드와 새 코드가 모두 배정을 불러야 한다"


@pytest.mark.parametrize("detail", [
    None, "글자", {}, {"productOrder": None}, snapshot(None, "S", "I"), snapshot("CANCEL_REQUEST", "S", "I"),
    snapshot("RETURN_DONE", "S", "I", kind="RETURN"), {"productOrder": {"totalPaymentAmount": "숫자 아님"}},
    {"productOrder": {"totalPaymentAmount": 890000.0, "productOrderStatus": "P" * 90}, "claimStatus": 3},
])
def test_연결_줄에_옮겨_적는_값이_같다(detail) -> None:
    same_answer("link_mirror:claim_mirror_values", detail)
