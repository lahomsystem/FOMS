"""영업 '내 할 일'에서 시공일이나 AS 방문일을 아직 못 정한 주문."""

from __future__ import annotations

import pytest

from db import db_session
from foms.areas.my_tasks.schemas import UndatedRow, Unplanned
from foms.areas.my_tasks.service.gather import gather
from foms.areas.my_tasks.service.undated import undated, unplanned, without_build_day
from models import User
from tests.domains.test_my_tasks_schedule import break_doc, handed_by, put_as
from tests.support.my_tasks_orders import NOW, make_seller, opened_as, put_order


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _undated(user: User) -> list[UndatedRow]:
    db_session.expire_all()
    return undated(gather(db_session, user, NOW))


def _visits(user: User) -> list[int]:
    """AS 방문일이 없는 주문의 번호."""
    return [row["id"] for row in _undated(user)]


def _unbuilt(user: User) -> list[int]:
    """시공일이 없는 주문의 번호."""
    db_session.expire_all()
    return [one.id for one in without_build_day(gather(db_session, user, NOW))]


def _old(user: User) -> list[Unplanned]:
    db_session.expire_all()
    return unplanned(gather(db_session, user, NOW))


def test_시공일만_잡으면_되는_주문이_먼저이고_그_안에서는_주문_번호_순이다(seller):
    first, second = put_order(seller, "MEASURE"), put_order(seller, "RECEIVED")
    build = put_order(seller, "PRODUCTION")
    assert _unbuilt(seller) == [build, first, second]


def test_AS_줄에는_접수_내용을_적는다(seller):
    number = put_as(seller, content="서랍 앞판 제작")
    assert _undated(seller) == [{"kind": "as", "id": number, "name": "가상손님", "item": "서랍 앞판 제작"}]


def test_실측일에_추후통보라고_적힌_주문은_미정이다(seller):
    later = put_order(seller, "MEASURE", measured="추후통보")
    put_order(seller, "MEASURE", measured="2026-12-28")
    assert _unbuilt(seller) == [later]


@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "실측"])
def test_실측을_다녀왔는데_시공일이_없으면_단계가_그대로여도_시공_미정이다(seller, stage):
    number = put_order(seller, stage, measured="2026-12-10, 2026-12-23", built="추후통보")
    put_order(seller, stage, measured="2026-12-10, 2026-12-28")
    put_order(seller, stage, measured="2026-12-10", built="2026-12-29")
    assert _unbuilt(seller) == [number]


def test_실측한_지_한_달이_넘은_주문은_따로_모은다(seller):
    older = put_order(seller, "MEASURE", measured="2026-10-02")
    newer = put_order(seller, "MEASURE", measured="2026-11-23", name="오래손님")
    edge = put_order(seller, "MEASURE", measured="2026-11-24")
    assert _unbuilt(seller) == [edge]
    assert _old(seller) == [
        {"id": newer, "name": "오래손님", "phone": "010-0000-0000", "measured": "2026-11-23", "item": "붙박이장"},
        {"id": older, "name": "가상손님", "phone": "010-0000-0000", "measured": "2026-10-02", "item": "붙박이장"},
    ]


def test_AS_만_받으려고_적은_주문은_시공_미정이_아니다(seller):
    put_as(seller, "MEASURE", state="COMPLETED", schedule={"measurement": {"date": "2026-12-10"}})
    assert (_unbuilt(seller), _old(seller)) == ([], [])


def test_자가실측을_마친_주문은_실측이_아니라_시공이_미정이다(seller):
    checks = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload")
    done = {"is_self_measurement": True, **dict.fromkeys(checks, True)}
    measured = put_order(seller, "MEASURE", columns=done)
    left = put_order(seller, "MEASURE", columns={"is_self_measurement": True})
    long_ago = put_order(seller, "MEASURE", columns=done, stage_at="2026-11-02T09:00")
    assert _unbuilt(seller) == [measured, left]
    assert [(row["id"], row["measured"]) for row in _old(seller)] == [(long_ago, "2026-11-02")]


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "생산"])
def test_실측이_끝나고_시공일이_없는_주문은_시공_미정이다(seller, stage):
    number = put_order(seller, stage, built="추후통보")
    assert _unbuilt(seller) == [number]


def test_시공일이_지났거나_시공이_끝난_주문은_시공_미정이_아니다(seller):
    put_order(seller, "CONSTRUCTION", built="2026-12-10")
    put_order(seller, "COMPLETED")
    assert _unbuilt(seller) == []


def test_AS_방문일이_잡혀_있어도_시공일이_없으면_시공_미정이다(seller):
    number = put_as(seller, "CONSTRUCTION", visit="2026-12-28")
    assert _unbuilt(seller) == [number]


def test_시공일도_AS_방문일도_없으면_두_곳에_나온다(seller):
    number = put_as(seller, "CONSTRUCTION")
    assert (_unbuilt(seller), _visits(seller)) == ([number], [number])


def test_AS_방문일이_이레_넘게_지났으면_다시_미정이다(seller):
    put_as(seller, visit="2026-12-28")
    put_as(seller, visit="2026-12-17")
    long_ago = put_as(seller, visit="2026-12-16")
    assert _visits(seller) == [long_ago]


def test_보류한_주문의_AS_도_방문일이_없으면_미정이다(seller):
    number = put_order(seller, "COMPLETED", columns={"status": "ON_HOLD"}, **opened_as())
    assert _visits(seller) == [number]


def test_끝난_AS_는_미정이_아니다(seller):
    put_as(seller, state="COMPLETED")
    assert _visits(seller) == []


def test_영업이_전하는_AS_는_갈_날이_없을_때만_미정이다(seller):
    other = make_seller("other", "다른영업")
    dated, passed, cleared = (put_order(other, "MEASURE", measured=day) for day in ("2026-12-28", "2026-12-01", ""))
    put_as(seller, shipment=handed_by(dated))
    put_as(seller, shipment=handed_by(passed))
    put_as(seller, shipment=handed_by(cleared, status="delivered"))
    put_as(seller, shipment={"sales_delivery": True, "sales_delivery_method": "parcel"})
    not_planned = put_as(seller, shipment={"sales_delivery": True})
    lost = put_as(seller, shipment=handed_by(cleared))
    assert _visits(seller) == [not_planned, lost]


def test_남의_주문은_안_나온다(seller):
    other = make_seller("other", "다른영업")
    put_order(other, "MEASURE")
    put_as(other)
    assert (_unbuilt(seller), _undated(seller)) == ([], [])


@pytest.mark.parametrize("broken", [
    {"items": "붙박이장"},
    {"items": ["붙박이장", None]},
    {"schedule": "추후통보"},
    {"schedule": {"measurement": "추후통보", "construction": ["미정"]}},
    {"shipment": {"sales_delivery": True, "sales_delivery_link": "실측 주문"}},
    {"as_lifecycle": {"current_cycle_id": "cycle-1", "cycles": "접수"}},
])
@pytest.mark.parametrize("stage", ["MEASURE", "PRODUCTION", "COMPLETED"])
def test_문서가_깨진_주문이_있어도_다른_주문은_그대로_나온다(seller, stage, broken):
    break_doc(put_as(seller, stage), broken)
    break_doc(put_order(seller, stage), broken)
    fine = put_order(seller, "MEASURE")
    assert fine in _unbuilt(seller)
