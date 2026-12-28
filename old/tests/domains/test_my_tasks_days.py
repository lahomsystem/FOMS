"""영업 '내 할 일' — 시공 · 실측 · AS 가는 날을 추리는 일과, 꼴이 어긋난 문서를 견디는 일(설계서 4절).

``gather(...).days`` 를 본다. 지금은 2026-12-24 목요일 16:00(한국 시각)이다. 이름은 모두 지어낸 것이다.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import update

from db import db_session
from foms.areas.my_tasks.service.days import OrderDays, visit_day
from foms.areas.my_tasks.service.gather import Gathered, gather
from foms.services.orders.sales_delivery_link import mark_delivered, set_method, write_link
from models import Order, User
from tests.support.my_tasks_orders import NOW, arrived, make_seller, opened_as, put_order

_AS = {"status": "AS_RECEIVED"}


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _gather(user: User) -> Gathered:
    db_session.expire_all()
    return gather(db_session, user, NOW)


def _days(user: User, number: int) -> OrderDays:
    return _gather(user).days[number]


def _as_doc(visit: str | None = None, *, state: str = "RECEIVED", **shipment: Any) -> dict[str, Any]:
    """AS 를 접수한 문서 칸. 출고 칸에 적을 것과 AS 방문일을 함께 줄 수 있다."""
    doc = opened_as(state=state)
    doc["shipment"].update(shipment)
    if visit:
        doc["schedule"] = {"as_visit": {"date": visit}}
    return doc


# ── 시공일 · 실측일 ──────────────────────────────────────────────────────────


def test_시공일이_여러_날이면_지난_날까지_이른_날부터_모두_든다(seller):
    number = put_order(seller, "CONSTRUCTION", built="2027-01-05,2026-12-01,2026-12-29")
    assert _days(seller, number).construction == ("2026-12-01", "2026-12-29", "2027-01-05")


def test_품목마다_다른_시공일이_모두_든다(seller):
    items = [{"product_name": "붙박이장", "construction_date": "2026-12-29"},
             {"product_name": "신발장", "construction_date": "2027-01-04"}]
    number = put_order(seller, "PRODUCTION", items=items)
    assert _days(seller, number).construction == ("2026-12-29", "2027-01-04")


def test_날짜_칸에_적힌_글은_날로_치지_않는다(seller):
    number = put_order(seller, "PRODUCTION", built="추후통보,2026-12-29", measured="미정,2026-12-10")
    days = _days(seller, number)
    assert (days.construction, days.measurement) == (("2026-12-29",), ("2026-12-10",))


def test_자가실측_네_가지를_마친_주문은_실측일이_없다(seller):
    done = {"is_self_measurement": True, "measurement_completed": True, "regional_sales_order_upload": True,
            "regional_blueprint_sent": True, "regional_order_upload": True}
    finished = put_order(seller, "PRODUCTION", measured="2026-12-28", columns=done)
    left = put_order(seller, "PRODUCTION", measured="2026-12-28",
                     columns={**done, "regional_order_upload": False})
    days = _gather(seller).days
    assert (days[finished].measurement, days[left].measurement) == ((), ("2026-12-28",))


# ── AS 방문 · 영업 전달 ──────────────────────────────────────────────────────


def test_AS_가_열린_주문의_방문일이_든다(seller):
    number = put_order(seller, "CS", columns=_AS, **_as_doc("2026-12-28"))
    days = _days(seller, number)
    assert (days.visits, days.delivery) == (("2026-12-28",), ())


def test_AS_가_끝난_주문의_방문일은_안_든다(seller):
    number = put_order(seller, "CS", columns={"status": "AS_COMPLETED"},
                       **_as_doc("2026-12-28", state="COMPLETED"))
    assert _days(seller, number).visits == ()


def _delivery_order(
    seller: User, *, ref_measured: str | None = "2026-12-29", classified: bool = True,
    how: str = "assigned", state: str = "RECEIVED", ref_columns: dict[str, Any] | None = None,
) -> int:
    """영업이 AS 물건을 전하기로 한 주문. 전달일은 함께 갈 다른 주문의 실측일이다.

    링크에는 배정할 때의 실측일로 '2026-12-28' 을 적어 둔다. 그 뒤 실측일이 바뀐 것으로 본다.
    """
    ref = put_order(seller, "MEASURE", measured=ref_measured, columns=ref_columns)
    doc = _as_doc("2026-12-28", state=state, sales_delivery=classified)
    write_link(doc, ref_order_id=ref, ref_date="2026-12-28", ref_manager=seller.name,
               actor_user_id=seller.id, actor_name=seller.name)
    if how == "delivered":
        mark_delivered(doc, by=seller.name)
    if how == "parcel":
        set_method(doc, "parcel")
    status = "AS_COMPLETED" if state == "COMPLETED" else "AS_RECEIVED"
    return put_order(seller, "CS", columns={"status": status}, **doc)


def test_영업_전달은_방문일_대신_함께_갈_주문의_지금_실측일에_든다(seller):
    days = _days(seller, _delivery_order(seller))
    assert (days.visits, days.delivery) == ((), ("2026-12-29",))


def test_함께_갈_주문의_실측일이_지워졌으면_전달일이_비어_있다(seller):
    days = _days(seller, _delivery_order(seller, ref_measured=None))
    assert (days.visits, days.delivery) == ((), ())


@pytest.mark.parametrize(
    "more",
    [{"how": "delivered"}, {"how": "parcel"}, {"state": "COMPLETED"},
     {"ref_columns": {"status": "DELETED"}}],
    ids=["이미_전함", "택배로_보냄", "AS_가_끝남", "함께_갈_주문이_지워짐"],
)
def test_전할_일이_없어진_AS_는_전달일이_없다(seller, more):
    assert _days(seller, _delivery_order(seller, **more)).delivery == ()


def test_영업_전달_분류를_끈_AS_도_배정이_있으면_방문과_전달이_함께_든다(seller):
    days = _days(seller, _delivery_order(seller, classified=False))
    assert (days.visits, days.delivery) == (("2026-12-28",), ("2026-12-29",))


# ── 시공을 마친 뒤 다시 잡은 시공일 ──────────────────────────────────────────


def test_본_시공자가_적힌_주문은_다시_잡은_시공일이_AS_방문이다(seller):
    number = put_order(seller, "CS", built="2026-11-10,2026-12-30", columns=_AS,
                       **_as_doc(main_installers=["가상기사"]))
    days = _days(seller, number)
    assert (days.construction, days.visits) == (("2026-11-10",), ("2026-12-30",))


def test_본_시공자_칸이_없는_옛_주문은_처음_시공한_지난_날이_AS_방문이_아니다(seller):
    number = put_order(seller, "CS", built="2026-11-10,2026-12-30", columns=_AS, **_as_doc())
    days = _days(seller, number)
    assert (days.construction, days.visits) == ((), ("2026-12-30",))


@pytest.mark.parametrize("installers", [{}, {"main_installers": ["가상기사"]}], ids=["옛_주문", "본_시공자_있음"])
def test_AS_를_받은_뒤의_지난_시공일은_AS_방문에_든다(seller, installers):
    number = put_order(seller, "CS", built="2026-11-10,2026-12-22", columns=_AS, **_as_doc(**installers))
    assert _days(seller, number).visits == ("2026-12-22",)


def test_AS_가_없는_주문의_시공일은_AS_방문이_아니다(seller):
    number = put_order(seller, "CONSTRUCTION", built="2026-11-10,2026-12-30")
    days = _days(seller, number)
    assert (days.construction, days.visits) == (("2026-11-10", "2026-12-30"), ())


# ── 재시공 재방문 ────────────────────────────────────────────────────────────


def _remake_order(seller: User, stage: str) -> int:
    cycle = {"cycle_id": "r1", "status": "RECEIVED", "visit": {"date": "2027-01-06", "workers": ["가상기사"]}}
    return put_order(seller, stage, built="2026-12-29", columns={"remake_status": "RECEIVED"},
                     remake={"current_cycle_id": "r1", "cycles": [cycle]})


@pytest.mark.parametrize(
    "switch, stage, expected",
    [("1", "CONSTRUCTION", ("2026-12-29", "2027-01-06")), ("0", "CONSTRUCTION", ("2026-12-29",)),
     ("1", "PRODUCTION", ("2026-12-29",))],
    ids=["스위치_켬", "스위치_끔", "시공_단계가_아님"],
)
def test_재시공_재방문일은_스위치를_켠_시공_단계에서만_시공에_든다(seller, monkeypatch, switch, stage, expected):
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", switch)
    assert _days(seller, _remake_order(seller, stage)).construction == expected


# ── AS 방문일 고르기 ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "visits, expected",
    [
        (("2026-12-10", "2026-12-28", "2027-01-05"), "2026-12-28"),
        (("2026-12-20", "2026-12-24"), "2026-12-24"),
        (("2026-12-18", "2026-12-22"), "2026-12-22"),
        (("2026-12-17",), "2026-12-17"),
        (("2026-12-16",), ""),
        ((), ""),
    ],
    ids=["앞날_가운데_가장_가까운_날", "오늘", "지난_날_가운데_마지막_날", "꼭_7일_전", "8일_전", "방문일_없음"],
)
def test_AS_방문일은_가까운_앞날이고_없으면_지난_7일_안의_마지막_날이다(visits, expected):
    assert visit_day(OrderDays(visits=visits), NOW.date()) == expected


# ── 꼴이 어긋난 문서 ─────────────────────────────────────────────────────────

_GROUPS = (
    "parties", "site", "schedule", "shipment", "workflow", "payment", "totals", "pricing",
    "as_drawing", "as_lifecycle", "assignments", "remake", "meta",
)
_LISTS = ("items", "drawing_transfer_history", "drawing_current_files", "quests")


def _break(number: int, key: str, value: Any) -> None:
    """이미 넣은 주문의 문서 한 칸만 바꾼다. 저장 때 도는 손질을 거치지 않고 옛 자료처럼 남긴다."""
    db_session.expire_all()
    doc = {**db_session.get(Order, number).structured_data, key: value}
    db_session.execute(update(Order).where(Order.id == number).values(structured_data=doc))
    db_session.commit()


@pytest.mark.parametrize(
    "key, value",
    [(key, value) for key in _GROUPS for value in ("옛 글", ["옛 목록"])]
    + [(key, value) for key in _LISTS for value in ("옛 글", {"옛": "묶음"})],
    ids=lambda one: one if isinstance(one, str) else type(one).__name__,
)
def test_문서의_큰_칸이_어긋나도_목록을_읽어_온다(seller, monkeypatch, key, value):
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    good = put_order(seller, "CONSTRUCTION", built="2026-12-29")
    broken = [
        put_order(seller, "CS", built="2026-11-10,2026-12-22", columns=_AS, **_as_doc()),  # 지난 시공일까지 따진다
        put_order(seller, "CONFIRM", built="2026-12-28", **arrived("2026-12-21T10:00")),
        _remake_order(seller, "CONSTRUCTION"),
        _delivery_order(seller),
    ]
    for number in broken:
        _break(number, key, value)
    found = _gather(seller)
    assert found.days[good].construction == ("2026-12-29",)
    assert set(broken) <= set(found.days)
