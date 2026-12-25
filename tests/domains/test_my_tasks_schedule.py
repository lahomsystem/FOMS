"""영업 '내 할 일'의 일정 — 오늘부터 잡혀 있는 시공 · 실측 · AS 와, 시공일이 지났는데 안 끝난 주문."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import update

from db import db_session
from foms.areas.my_tasks.schemas import ScheduleRow
from foms.areas.my_tasks.service.as_drawings import as_drawings
from foms.areas.my_tasks.service.gather import gather
from foms.areas.my_tasks.service.payments import unpaid
from foms.areas.my_tasks.service.schedule import overdue, schedule
from models import Order, User
from tests.support.my_tasks_orders import (
    NOW,
    arrived,
    as_round,
    make_seller,
    opened_as,
    put_order,
    recent,
)

BUILD, MEASURE, AS = "construction", "measurement", "as"


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def rows_of(user: User) -> list[ScheduleRow]:
    db_session.expire_all()
    got = gather(db_session, user, NOW)
    return schedule(got, as_drawings(got), unpaid(got))


def _late(user: User) -> list[ScheduleRow]:
    db_session.expire_all()
    got = gather(db_session, user, NOW)
    return overdue(got, unpaid(got))


def _plans(user: User) -> list[tuple[str, str, int]]:
    return [(row["date"], row["kind"], row["id"]) for row in rows_of(user)]


def _items(user: User) -> list[str]:
    return [row["item"] for row in rows_of(user)]


def break_doc(number: int, broken: dict[str, Any]) -> None:
    """넣어 둔 주문의 문서 칸을 망가뜨린다. 저장할 때 도는 손질을 거치지 않아 옛 자료처럼 남는다."""
    db_session.expire_all()
    doc = {**db_session.get(Order, number).structured_data, **broken}
    db_session.execute(update(Order).where(Order.id == number).values(structured_data=doc))
    db_session.commit()


def put_as(
    owner: User,
    stage: str = "COMPLETED",
    *,
    visit: str = "",
    built: str = "",
    content: str = "문짝 수정",
    state: str = "RECEIVED",
    shipment: dict[str, Any] | None = None,
    **doc: Any,
) -> int:
    """AS 를 접수한 주문. `shipment` 는 접수 글이 든 칸에 더할 것이다."""
    opened = opened_as(content=content, state=state)
    return put_order(owner, stage, columns={"status": f"AS_{state}"}, **{
        **opened,
        "schedule": {"construction": {"date": built}, "as_visit": {"date": visit}},
        "shipment": {**opened["shipment"], **(shipment or {})},
        **doc,
    })


def test_같은_날은_시공_실측_AS_차례이고_그_안에서는_주문_번호_순이다(seller):
    visit = put_as(seller, visit="2026-12-28")
    measure = put_order(seller, "MEASURE", measured="2026-12-28")
    builds = [put_order(seller, "PRODUCTION", built="2026-12-28") for _ in range(2)]
    sooner = put_order(seller, "MEASURE", measured="2026-12-27")
    assert _plans(seller) == [
        ("2026-12-27", MEASURE, sooner), ("2026-12-28", BUILD, builds[0]), ("2026-12-28", BUILD, builds[1]),
        ("2026-12-28", MEASURE, measure), ("2026-12-28", AS, visit),
    ]


def test_줄에는_손님과_주소와_품목을_적는다(seller):
    number = put_order(seller, "MEASURE", measured="2026-12-28", items=[{"product_name": "신발장"}, {"product_name": "책장"}])
    assert rows_of(seller) == [{
        "date": "2026-12-28", "kind": MEASURE, "id": number, "name": "가상손님", "phone": "010-0000-0000",
        "item": "신발장 외 1", "address": "서울시 가상구 시험로 1", "tags": [],
    }]


def test_제품마다_시공일이_다르면_날마다_한_줄씩_나온다(seller):
    number = put_order(seller, "PRODUCTION", built="2026-12-28", items=[
        {"product_name": "붙박이장", "construction_date": "2026-12-28"},
        {"product_name": "신발장", "construction_date": "2026-12-30"},
        {"product_name": "책장", "construction_date": "2026-12-30"},
    ])
    assert _plans(seller) == [("2026-12-28", BUILD, number), ("2026-12-30", BUILD, number)]


def test_지난_날은_안_나오고_오늘은_나온다(seller):
    number = put_order(seller, "CONSTRUCTION", built="2026-12-23, 2026-12-24")
    put_order(seller, "MEASURE", measured="2026-12-23")
    put_as(seller, visit="2026-12-23")
    assert _plans(seller) == [("2026-12-24", BUILD, number)]


@pytest.mark.parametrize(("content", "item"), [
    ("<p><br></p><p>경첩 교체</p><p>오전에 가기</p>", "경첩 교체"),
    ("가" * 61, "가" * 60),
    ("", "붙박이장"),
    ("<p> </p>", "붙박이장"),
])
def test_AS_줄에는_접수_내용의_첫_줄을_적는다(seller, content, item):
    put_as(seller, visit="2026-12-28", content=content)
    assert _items(seller) == [item]


def test_AS_와_시공이_같은_날이면_두_줄이다(seller):
    number = put_as(seller, "CONSTRUCTION", visit="2026-12-28", built="2026-12-28",
                    shipment={"main_installers": ["가상기사"]})
    assert _plans(seller) == [("2026-12-28", BUILD, number), ("2026-12-28", AS, number)]


def test_자가실측을_마친_주문의_실측일은_안_나온다(seller):
    checks = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload")
    done = {"is_self_measurement": True, **dict.fromkeys(checks, True)}
    put_order(seller, "MEASURE", measured="2026-12-28", columns=done)
    left = put_order(seller, "MEASURE", measured="2026-12-28", columns={**done, "regional_order_upload": False})
    assert _plans(seller) == [("2026-12-28", MEASURE, left)]


@pytest.mark.parametrize(("switch", "days"), [("1", ["2026-12-29"]), ("0", [])])
def test_재시공으로_다시_가는_날은_재시공을_켰을_때만_시공으로_나온다(seller, monkeypatch, switch, days):
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", switch)
    put_order(seller, "CONSTRUCTION", built="2026-12-20", columns={"remake_status": "MADE"}, remake={
        "current_cycle_id": "again",
        "cycles": [{"cycle_id": "again", "status": "MADE", "visit": {"date": "2026-12-29", "workers": ["가상기사"]}}],
    })
    assert [(row["date"], row["kind"]) for row in rows_of(seller)] == [(day, BUILD) for day in days]


def test_시공을_마친_뒤_다시_잡은_시공일은_AS_로_나온다(seller):
    number = put_as(seller, built="2026-12-10, 2026-12-28", shipment={"main_installers": ["가상기사"]})
    assert _plans(seller) == [("2026-12-28", AS, number)]


def test_끝난_AS_는_안_나온다(seller):
    put_as(seller, visit="2026-12-28", state="COMPLETED")
    going = put_as(seller, visit="2026-12-28")
    assert _plans(seller) == [("2026-12-28", AS, going)]


def test_남의_주문은_안_나온다(seller):
    put_order(make_seller("other", "다른영업"), "PRODUCTION", built="2026-12-28")
    assert rows_of(seller) == []


# 영업이 AS 물건을 전하러 가는 날


def handed_by(ref: int, manager: Any = "시험영업", *, delivery: bool = True, **link: Any) -> dict[str, Any]:
    """실측 가는 길에 AS 물건을 전하기로 한 주문의 출고 칸. 약속한 날은 정할 때의 실측일로 굳어 있다."""
    return {
        "sales_delivery": delivery,
        "sales_delivery_link": {
            "ref_order_id": ref, "ref_date": "2026-12-27", "ref_manager": manager, "status": "assigned", **link,
        },
    }


def _measuring(measured: str) -> int:
    """함께 갈 실측 주문. 다른 영업의 주문이라 일정에는 따로 나오지 않는다."""
    other = db_session.query(User).filter_by(username="other").first() or make_seller("other", "다른영업")
    return put_order(other, "MEASURE", measured=measured)


def test_실측일이_바뀌면_전하러_가는_날도_따라_바뀐다(seller):
    number = put_as(seller, shipment=handed_by(_measuring("2026-12-29")))
    assert _plans(seller) == [("2026-12-29", AS, number)]


def test_실측일이_여러_날이면_앞으로_올_가장_가까운_하루만_나온다(seller):
    number = put_as(seller, shipment=handed_by(_measuring("2026-12-22, 2026-12-28, 2026-12-30")))
    assert _plans(seller) == [("2026-12-28", AS, number)]


def test_실측일이나_실측_주문이_지워지면_전하러_가는_날도_없다(seller):
    put_as(seller, shipment=handed_by(_measuring("")))
    gone = _measuring("2026-12-28")
    put_as(seller, shipment=handed_by(gone))
    db_session.get(Order, gone).status = "DELETED"
    db_session.commit()
    assert rows_of(seller) == []


@pytest.mark.parametrize(("manager", "item"), [
    ("시험영업", "영업 전달"), (" 시험영업 ", "영업 전달"), ("", "영업 전달"), (None, "영업 전달"),
    ("다른영업", "영업 전달 · 담당 다른영업"),
])
def test_다른_사람이_전하러_가면_담당_이름을_적는다(seller, manager, item):
    put_as(seller, shipment=handed_by(_measuring("2026-12-28"), manager))
    assert _items(seller) == [item]


def test_담당_이름은_대소문자를_가리지_않는다(app):
    seller = make_seller(name="Kim")
    put_as(seller, shipment=handed_by(_measuring("2026-12-28"), "KIM"))
    assert _items(seller) == ["영업 전달"]


def test_이미_전했거나_택배로_보내면_안_나온다(seller):
    ref = _measuring("2026-12-28")
    put_as(seller, shipment=handed_by(ref, status="delivered"))
    put_as(seller, shipment={**handed_by(ref), "sales_delivery_method": "parcel"})
    assert rows_of(seller) == []


def test_시공팀도_가고_영업도_전하면_두_날이_모두_나온다(seller):
    put_as(seller, visit="2026-12-30", shipment=handed_by(_measuring("2026-12-28"), delivery=False))
    assert [(row["date"], row["item"]) for row in rows_of(seller)] == [
        ("2026-12-28", "영업 전달"), ("2026-12-30", "문짝 수정"),
    ]


def test_시공팀과_영업이_같은_날_가면_시공팀_줄만_남는다(seller):
    put_as(seller, visit="2026-12-28", shipment=handed_by(_measuring("2026-12-28"), delivery=False))
    assert _items(seller) == ["문짝 수정"]


# 시공 줄 딱지: 시공일까지 남은 일을 빠짐없이

SELF_DONE = dict.fromkeys(
    ("is_self_measurement", "measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent",
     "regional_order_upload"), True,
)
#: 3영업일의 마지막 날과 그다음 날. 12/25 는 쉬는 날이고 그다음은 주말이다.
SOON, FAR = "2026-12-30", "2026-12-31"
OWES = {"totals": {"balance_amount": 480_000}}


def _tags(user: User, stage: str, built: str = FAR, **more: Any) -> list[tuple[str, str]]:
    """그 단계의 주문 하나를 넣고 시공 줄에 붙은 딱지를 본다."""
    number = put_order(user, stage, built=built, **more)
    (found,) = (row["tags"] for row in rows_of(user) if row["id"] == number and row["kind"] == BUILD)
    return found


@pytest.mark.parametrize(("stage", "more", "text"), [
    ("RECEIVED", {}, "실측일 미정"),
    ("MEASURE", {}, "실측일 미정"),
    ("MEASURE", {"measured": "추후통보"}, "실측일 미정"),
    ("MEASURE", {"measured": "2026-12-24"}, "실측 12/24"),
    ("실측", {"measured": "2026-12-20, 2026-12-30"}, "실측 12/30"),
    ("MEASURE", {"measured": "2026-12-23"}, "실측 완료 전"),
    ("MEASURE", {"columns": SELF_DONE}, "실측 완료 전"),
    ("DRAWING", {}, "도면 작업 중"),
    ("DRAWING", arrived("2026-12-21T10:00", status="RETURNED"), "도면 작업 중"),
    ("DRAWING", arrived("2026-12-21T10:00"), "고객컨펌 전"),
    ("CONFIRM", arrived("2026-12-21T10:00"), "고객컨펌 전"),
    ("CONFIRM", arrived("2026-12-21T10:00", status="CONFIRMED"), "생산 전"),
    ("PRODUCTION", arrived("2026-12-21T10:00"), "고객컨펌 전"),
    ("PRODUCTION", arrived("2026-12-21T10:00", status="RETURNED"), "도면 작업 중"),
])
def test_시공_줄에는_아직_안_끝난_단계를_적는다(seller, stage, more, text):
    assert _tags(seller, stage, **more) == [("warn", text)]


@pytest.mark.parametrize("stage", ["PRODUCTION", "생산", "CONSTRUCTION", "시공"])
def test_남은_일이_없으면_확인_끝이라고_적는다(seller, stage):
    assert _tags(seller, stage) == [("ok", "✓ 확인 끝")]


@pytest.mark.parametrize("stage", ["COMPLETED", "CS"])
def test_오늘_시공이_끝난_주문은_시공_완료라고_적는다(seller, stage):
    assert _tags(seller, stage, "2026-12-24", stage_at=recent()) == [("ok", "✓ 시공 완료")]


def test_시공이_끝났다는데_갈_날이_남은_주문에는_다_됐다고_적지_않는다(seller):
    assert _tags(seller, "COMPLETED", FAR, stage_at=recent()) == []
    assert _tags(seller, "COMPLETED", FAR, stage_at=recent(), **OWES) == [("warn", "잔금 48만")]


@pytest.mark.parametrize(("status", "text"), [
    ("TRANSFERRED", "고객컨펌 전"), ("returned", "도면 작업 중"), ("CONFIRMED", "생산 전"),
])
def test_도면_상태가_옛_칸에만_있어도_남은_일을_적는다(seller, status, text):
    assert _tags(seller, "CONFIRM", drawing={"status": status}) == [("warn", text)]


def test_시공_직전에_도면이_다시_오면_확인_끝이_아니다(seller):
    assert _tags(seller, "CONSTRUCTION", **arrived("2026-12-23T10:00")) == [("warn", "고객컨펌 전")]


def test_어디까지_왔는지_모르는_옛_주문에는_다_됐다고_적지_않는다(seller):
    assert _tags(seller, "보류") == []


@pytest.mark.parametrize(("built", "expected"), [
    ("2026-12-24", ("risk", "출고 전")), ("2026-12-25", ("risk", "출고 전")), ("2026-12-26", ("ok", "✓ 확인 끝")),
])
def test_생산_중인_주문은_시공_전날부터_출고_전이라고_적는다(seller, built, expected):
    assert _tags(seller, "PRODUCTION", built) == [expected]


@pytest.mark.parametrize(("built", "tone"), [("2026-12-24", "risk"), (SOON, "risk"), (FAR, "warn")])
def test_쉬는_날을_빼고_사흘_안이면_급한_색이다(seller, built, tone):
    assert _tags(seller, "DRAWING", built, **OWES) == [(tone, "도면 작업 중"), (tone, "잔금 48만")]


def test_단계와_잔금이_함께_남으면_둘_다_적는다(seller):
    assert _tags(seller, "PRODUCTION", "2026-12-25", **OWES) == [("risk", "출고 전"), ("risk", "잔금 48만")]
    assert _tags(seller, "CONSTRUCTION", **OWES) == [("warn", "잔금 48만")]


def test_잔금_확인을_누른_주문에는_잔금을_적지_않는다(seller):
    assert _tags(seller, "CONSTRUCTION", payment={"balance_confirmed": True}, **OWES) == [("ok", "✓ 확인 끝")]


def test_시공일이_여럿이면_날마다_그날에_맞는_딱지를_붙인다(seller):
    put_order(seller, "PRODUCTION", built="2026-12-25, 2026-12-31", **OWES)
    assert [row["tags"] for row in rows_of(seller)] == [
        [("risk", "출고 전"), ("risk", "잔금 48만")], [("warn", "잔금 48만")],
    ]


def test_실측_줄에는_딱지가_없고_AS_줄에는_확인할_AS_도면이_있을_때만_붙는다(seller):
    put_order(seller, "MEASURE", measured="2026-12-28", **OWES)
    quiet = put_as(seller, visit="2026-12-28")
    drawn = put_as(seller, visit="2026-12-28")
    doc = opened_as(as_round("TRANSFERRED", ("TRANSFER", "2026-12-23T10:00", "")))
    break_doc(drawn, {key: doc[key] for key in ("as_lifecycle", "as_drawing", "as_drawing_status")})
    assert {row["id"]: row["tags"] for row in rows_of(seller) if row["kind"] == AS} == {
        quiet: [], drawn: [("warn", "AS 도면 확인 전")],
    }
    assert [row["tags"] for row in rows_of(seller) if row["kind"] == MEASURE] == [[]]


# 시공일이 지났는데 안 끝난 주문


@pytest.mark.parametrize(("stage", "text"), [
    ("RECEIVED", "실측일 미정"), ("MEASURE", "실측일 미정"), ("DRAWING", "도면 작업 중"),
    ("PRODUCTION", "출고 전"), ("CONSTRUCTION", "시공 완료 전"), ("시공", "시공 완료 전"),
])
def test_시공일이_지났는데_안_끝난_주문은_어느_단계든_나온다(seller, stage, text):
    number = put_order(seller, stage, built="2026-10-23", **OWES)
    assert _late(seller) == [{
        "date": "2026-10-23", "kind": BUILD, "id": number, "name": "가상손님", "phone": "010-0000-0000",
        "item": "붙박이장", "address": "서울시 가상구 시험로 1", "tags": [("risk", text), ("risk", "잔금 48만")],
    }]


@pytest.mark.parametrize("stage", ["COMPLETED", "CS", "보류"])
def test_시공이_끝났거나_어디까지_왔는지_모르는_주문은_지난_주문이_아니다(seller, stage):
    put_order(seller, stage, built="2026-12-22", stage_at=recent())
    assert _late(seller) == []


def test_시공하러_갈_날이_남아_있으면_지난_주문이_아니다(seller):
    today = put_order(seller, "CONSTRUCTION", built="2026-12-24")
    again = put_order(seller, "CONSTRUCTION", built="2026-12-10, 2026-12-28")
    assert _late(seller) == []
    assert [row["id"] for row in rows_of(seller)] == [today, again]


_SHOES, _BOOKS = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"


def _split(seller: User, stage: str = "CONSTRUCTION", **more: Any) -> int:
    """제품마다 시공일이 다른 주문. 신발장은 12월 20일, 책장은 12월 29일이다."""
    items = [
        {"product_name": "신발장", "uid": _SHOES, "construction_date": "2026-12-20"},
        {"product_name": "책장", "uid": _BOOKS, "construction_date": "2026-12-29"},
    ]
    return put_order(seller, stage, items=items, **more)


def test_제품마다_날이_다른_주문은_못_끝낸_앞_제품이_지난_주문으로_나온다(seller):
    number = _split(seller)
    assert [(row["date"], row["id"], row["tags"]) for row in _late(seller)] == [
        ("2026-12-20", number, [("risk", "시공 완료 전")]),
    ]
    assert [(row["date"], row["id"]) for row in rows_of(seller)] == [("2026-12-29", number)]


def test_앞_제품에_시공_끝_표시가_있으면_지난_주문이_아니다(seller):
    _split(seller, item_construction_done={_SHOES: {"date": "2026-12-20"}})
    assert _late(seller) == []


def test_제품별_시공_끝을_안_쓰면_갈_날이_남은_주문은_지난_주문이_아니다(seller, monkeypatch):
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "0")
    _split(seller)
    assert _late(seller) == []


def test_지난_주문은_최근_것부터_서고_마지막_시공일을_적는다(seller):
    older = put_order(seller, "CONSTRUCTION", built="2026-12-18")
    newer = put_order(seller, "PRODUCTION", built="2026-12-11, 2026-12-22")
    assert [(row["date"], row["id"]) for row in _late(seller)] == [("2026-12-22", newer), ("2026-12-18", older)]


def test_남의_주문은_지난_주문에도_안_나온다(seller):
    put_order(make_seller("other", "다른영업"), "CONSTRUCTION", built="2026-12-22")
    assert _late(seller) == []


# 깨진 문서


@pytest.mark.parametrize("broken", [
    {"items": "붙박이장"},
    {"items": ["붙박이장", None]},
    {"items": [{"product_name": {"글": "붙박이장"}}]},
    {"shipment": "문짝 수정"},
    {"shipment": {"as_content": ["문짝"], "as_log": "메모", "sales_delivery_link": "실측 주문"}},
    {"shipment": {"as_log": ["메모", None], "sales_delivery": True, "sales_delivery_link": {"ref_order_id": "9"}}},
    {"as_lifecycle": "접수"},
    {"as_lifecycle": {"current_cycle_id": "cycle-1", "cycles": ["접수", None]}},
    {"parties": {"customer": "가상손님", "manager": {"name": "시험영업"}}},
    {"site": "서울시"},
])
def test_문서가_깨진_주문이_있어도_다른_주문은_그대로_나온다(seller, broken):
    break_doc(put_as(seller, visit="2026-12-28"), broken)
    fine = put_order(seller, "PRODUCTION", built="2026-12-29")
    assert ("2026-12-29", BUILD, fine) in _plans(seller)
