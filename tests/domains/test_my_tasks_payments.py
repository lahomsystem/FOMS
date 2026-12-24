"""영업 '내 할 일'의 잔금 — 곧 시공인데 다 받지 못한 주문과, 시공이 끝났는데 다 받지 못한 주문."""

from __future__ import annotations

import datetime
from typing import Any

import pytest

from db import db_session
from foms.areas.my_tasks.schemas import Payment
from foms.areas.my_tasks.service.gather import gather
from foms.areas.my_tasks.service.payments import payments, unpaid, unpaid_after
from models import User
from tests.support.my_tasks_orders import KST, NOW, make_seller, opened_as, put_order, recent

#: 목요일. 뒤에 공휴일이 없어 주말만 낀다.
PLAIN_THURSDAY = datetime.datetime(2026, 12, 10, 16, 0, tzinfo=KST)


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _payments(user: User, now: datetime.datetime = NOW) -> list[Payment]:
    db_session.expire_all()
    got = gather(db_session, user, now)
    return payments(got, unpaid(got))


def _after(user: User, now: datetime.datetime = NOW) -> list[Payment]:
    db_session.expire_all()
    got = gather(db_session, user, now)
    return unpaid_after(got, unpaid(got))


def _numbers(user: User, now: datetime.datetime = NOW) -> list[int]:
    return [row["id"] for row in _payments(user, now)]


def _owes(user: User, built: str, won: Any = 480_000, **more: Any) -> int:
    return put_order(user, "CONSTRUCTION", built=built, totals={"balance_amount": won}, **more)


def test_줄에는_남은_잔금과_시공일과_품목을_적는다(seller):
    number = _owes(seller, "2026-12-26", items=[{"product_name": "신발장"}, {"product_name": "붙박이장"}])
    assert _payments(seller) == [{
        "id": number, "name": "가상손님", "phone": "010-0000-0000", "amount": "48만", "due": "2026-12-26",
        "item": "신발장 외 1",
    }]


def test_주말을_빼고_사흘_안에_시공하는_주문만_나온다(seller):
    today, tuesday = _owes(seller, "2026-12-10"), _owes(seller, "2026-12-15")
    _owes(seller, "2026-12-16")
    _owes(seller, "2026-12-09")
    assert _numbers(seller, PLAIN_THURSDAY) == [today, tuesday]


def test_주말에_시공하는_주문도_나온다(seller):
    saturday = _owes(seller, "2026-12-12")
    assert _numbers(seller, PLAIN_THURSDAY) == [saturday]


def test_잔금_확인을_누른_주문은_빠진다(seller):
    _owes(seller, "2026-12-26", payment={"balance_confirmed": True})
    waiting = _owes(seller, "2026-12-26", payment={"balance_confirmed": False})
    assert _numbers(seller) == [waiting]


@pytest.mark.parametrize("won", [0, None, "미정"])
def test_잔금이_없거나_모르는_주문은_빠진다(seller, won):
    _owes(seller, "2026-12-26", won)
    waiting = _owes(seller, "2026-12-26")
    assert _numbers(seller) == [waiting]


def test_시공일이_둘이면_앞으로_올_가까운_날을_적는다(seller):
    _owes(seller, "2026-12-20, 2026-12-28, 2026-12-29")
    assert [row["due"] for row in _payments(seller)] == ["2026-12-28"]


def test_시공일이_가까운_것부터_서고_같은_날은_주문_번호_순이다(seller):
    later, first, second = (_owes(seller, day) for day in ("2026-12-28", "2026-12-26", "2026-12-26"))
    assert _numbers(seller) == [first, second, later]


def test_실측만_가까운_주문은_나오지_않는다(seller):
    put_order(seller, "MEASURE", measured="2026-12-26", totals={"balance_amount": 480_000})
    assert _payments(seller) == []


def test_남의_주문은_나오지_않는다(seller):
    _owes(make_seller("other", "다른영업"), "2026-12-26")
    assert _payments(seller) == []


def test_품목이_깨진_주문이_있어도_다른_주문은_그대로_나온다(seller):
    broken = _owes(seller, "2026-12-26", items="붙박이장", payment="완납", pricing="48만")
    put_order(seller, "CONSTRUCTION", built="2026-12-26", items=["붙박이장", None], totals="없음")
    fine = _owes(seller, "2026-12-26")
    assert [(row["id"], row["item"]) for row in _payments(seller)] == [(broken, ""), (fine, "붙박이장")]


# 시공이 끝난 주문


def _built(user: User, built: str, won: Any = 480_000, stage: str = "COMPLETED", **more: Any) -> int:
    return put_order(user, stage, built=built, stage_at=recent(), totals={"balance_amount": won}, **more)


def test_시공이_끝났는데_잔금이_남은_주문은_시공한_날을_적는다(seller):
    number = _built(seller, "2026-12-19", 350_000)
    assert _after(seller) == [{
        "id": number, "name": "가상손님", "phone": "010-0000-0000", "amount": "35만", "due": "2026-12-19",
        "item": "붙박이장",
    }]
    assert _payments(seller) == []


def test_시공한_지_삼십_일까지만_나오고_최근_것부터_선다(seller):
    _built(seller, "2026-11-23")
    edge, newer = _built(seller, "2026-11-24"), _built(seller, "2026-12-23")
    assert [row["id"] for row in _after(seller)] == [newer, edge]


def test_AS_를_접수한_주문도_나온다(seller):
    opened = opened_as()
    number = _built(seller, "2026-12-10", stage="CS", columns={"status": "AS_RECEIVED"}, **opened)
    assert [(row["id"], row["due"]) for row in _after(seller)] == [(number, "2026-12-10")]


def test_시공이_끝난_주문도_잔금_확인을_누르면_빠진다(seller):
    _built(seller, "2026-12-19", payment={"balance_confirmed": True})
    _built(seller, "2026-12-19", 0)
    waiting = _built(seller, "2026-12-19")
    assert [row["id"] for row in _after(seller)] == [waiting]


def test_시공이_안_끝났거나_시공하러_갈_날이_남은_주문은_빼고_일정에서_본다(seller):
    _owes(seller, "2026-12-19")
    _built(seller, "2026-12-24")
    _built(seller, "2026-12-10, 2026-12-28")
    assert _after(seller) == []


def test_시공이_끝난_남의_주문은_나오지_않는다(seller):
    _built(make_seller("other", "다른영업"), "2026-12-19")
    assert _after(seller) == []
