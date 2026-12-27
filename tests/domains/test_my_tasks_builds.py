"""영업 '내 할 일'의 고객 줄 — 시공일 차례, 단계마다의 날과 늦음, 이 자리에서 할 수 있는 일.

오늘은 2026-12-24(목)이다. 12/25 와 1/1 은 쉬는 날이다.
"""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.my_tasks.schemas import Build, Step
from foms.services.production.steps import PRODUCTION_WORK_STEP_DEFS
from models import ProductionRun, User
from tests.support.my_tasks_orders import arrived, board, make_seller, opened_as, put_link, put_order, put_send, recent, utc_text
from tests.support.session_login import login_user

OWES = {"totals": {"balance_amount": 480_000}}
SELF_DONE = dict.fromkeys(
    ("is_self_measurement", "measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent",
     "regional_order_upload"), True,
)
FAR = "2027-01-20"


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _row(user: User, stage: str, **more: Any) -> Build:
    """그 단계의 주문 하나를 넣고 고객 줄을 본다."""
    number = put_order(user, stage, **more)
    data = board(user)
    (found,) = (row for row in (*data["builds"], *data["unbuilt"]) if row["id"] == number)
    return found


def _now(row: Build) -> Step:
    (step,) = (step for step in row["steps"] if step["state"] == "now")
    return step


def _states(row: Build) -> list[str]:
    return [step["state"] for step in row["steps"]]


# 차례와 줄에 적는 것


def test_시공일이_빠른_고객부터_서고_날이_같으면_주문_번호_순이다(seller):
    later = put_order(seller, "PRODUCTION", built="2026-12-30")
    first = put_order(seller, "DRAWING", built="2026-12-28")
    second = put_order(seller, "CONSTRUCTION", built="2026-12-28")
    today = put_order(seller, "CONSTRUCTION", built="2026-12-24")
    assert [row["id"] for row in board(seller)["builds"]] == [today, first, second, later]


def test_줄에는_손님과_주소와_품목과_남은_잔금을_적는다(seller):
    row = _row(seller, "PRODUCTION", built="2026-12-30", items=[{"product_name": "신발장"}, {"product_name": "책장"}], **OWES)
    assert (row["name"], row["phone"], row["item"], row["address"], row["due"], row["balance"]) == (
        "가상손님", "010-0000-0000", "신발장 외 1", "서울시 가상구 시험로 1", "2026-12-30", "48만",
    )


def test_잔금_확인을_누른_주문에는_잔금을_적지_않는다(seller):
    assert _row(seller, "PRODUCTION", built="2026-12-30", payment={"balance_confirmed": True}, **OWES)["balance"] == ""


@pytest.mark.parametrize(("built", "soon"), [("2026-12-24", True), ("2026-12-30", True), ("2026-12-31", False)])
def test_쉬는_날을_빼고_사흘_안이면_시공이_코앞이다(seller, built, soon):
    assert _row(seller, "PRODUCTION", built=built)["soon"] is soon


def test_시공일이_여럿이면_가장_가까운_날로_한_줄이고_나머지_날도_준다(seller):
    row = _row(seller, "PRODUCTION", built="2026-12-23, 2026-12-28, 2026-12-30, 2027-01-04")
    assert (row["due"], row["also"]) == ("2026-12-28", ["2026-12-30", "2027-01-04"])


@pytest.mark.parametrize(("switch", "days"), [("1", ["2026-12-29"]), ("0", [])])
def test_재시공으로_다시_가는_날은_재시공을_켰을_때만_나온다(seller, monkeypatch, switch, days):
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", switch)
    put_order(seller, "CONSTRUCTION", built="2026-12-20", columns={"remake_status": "MADE"}, remake={
        "current_cycle_id": "again",
        "cycles": [{"cycle_id": "again", "status": "MADE", "visit": {"date": "2026-12-29", "workers": ["가상기사"]}}],
    })
    assert [row["due"] for row in board(seller)["builds"]] == days


def test_남의_주문은_안_나온다(seller):
    other = make_seller("other", "다른영업")
    put_order(other, "PRODUCTION", built="2026-12-28")
    put_order(other, "PRODUCTION")
    data = board(seller)
    assert (data["builds"], data["unbuilt"]) == ([], [])


# 지금 어느 단계인지


@pytest.mark.parametrize(("stage", "more", "key"), [
    ("RECEIVED", {}, "measure"),
    ("MEASURE", {"measured": "2026-12-23"}, "measure"),
    ("실측", {"measured": "2026-12-28"}, "measure"),
    ("MEASURE", arrived("2026-12-21T10:00"), "confirm"),
    ("DRAWING", {}, "drawing"),
    ("DRAWING", arrived("2026-12-21T10:00", status="RETURNED"), "drawing"),
    ("DRAWING", arrived("2026-12-21T10:00"), "confirm"),
    ("CONFIRM", {"drawing": {"status": "TRANSFERRED"}}, "confirm"),
    ("CONFIRM", arrived("2026-12-21T10:00", status="CONFIRMED"), "production"),
    ("PRODUCTION", {}, "production"),
    ("생산", {}, "production"),
    ("PRODUCTION", arrived("2026-12-21T10:00"), "confirm"),
    ("PRODUCTION", arrived("2026-12-21T10:00", status="RETURNED"), "drawing"),
    ("CONSTRUCTION", {}, "build"),
    ("시공", {}, "build"),
    ("CONSTRUCTION", arrived("2026-12-23T10:00"), "confirm"),
])
def test_지금_단계는_도면_상태를_먼저_보고_정한다(seller, stage, more, key):
    row = _row(seller, stage, built=FAR, **more)
    now = _states(row).index("now")
    assert row["steps"][now]["key"] == key
    assert _states(row) == ["done"] * now + ["now"] + ["todo"] * (4 - now)


@pytest.mark.parametrize("stage", ["COMPLETED", "CS"])
def test_오늘_시공이_끝난_주문은_모두_끝남이고_갈_날이_남으면_시공만_남는다(seller, stage):
    done = _row(seller, stage, built="2026-12-24", stage_at=recent())
    again = _row(seller, stage, built="2026-12-30", stage_at=recent())
    assert _states(done) == ["done"] * 5
    assert _states(again) == ["done"] * 4 + ["now"]
    assert _now(again)["note"] == "다시 시공하러 가는 날이 남았습니다."


def test_어디까지_왔는지_모르는_옛_주문에는_끝났다고_적지_않는다(seller):
    assert _states(_row(seller, "보류", built=FAR)) == ["todo"] * 5


# 끝난 날 · 끝나야 하는 날 · 늦음


def test_끝난_단계에는_끝난_날을_적는다(seller):
    row = _row(
        seller, "CONSTRUCTION", measured="2026-12-08, 2026-12-10", built="2026-12-28", stage_at="2026-12-22T20:00",
        drawing_confirmed_at=utc_text("2026-12-17T10:00") + "+00:00", **arrived("2026-12-14T10:00", status="CONFIRMED"),
    )
    assert [step["day"] for step in row["steps"]] == ["2026-12-10", "2026-12-14", "2026-12-17", "2026-12-22", "2026-12-28"]


def test_끝난_날이_남아_있지_않으면_빈_글이다(seller):
    assert [step["day"] for step in _row(seller, "PRODUCTION", built="2026-12-28")["steps"]] == ["", "", "", "", "2026-12-28"]


@pytest.mark.parametrize(("measured", "day"), [
    ("2026-12-28", "2026-12-28"), ("2026-12-20, 2026-12-28", "2026-12-28"), ("2026-12-22", "2026-12-22"), ("추후통보", ""),
])
def test_실측_전에는_실측하러_갈_날을_적고_지났으면_지난_날을_적는다(seller, measured, day):
    assert _now(_row(seller, "MEASURE", measured=measured, built=FAR))["day"] == day


def test_쉬는_날을_빼고_시공일에서_거꾸로_센_날까지_끝나야_한다(seller):
    """1월 5일(화)의 1 · 2 · 3 · 4영업일 전. 1월 1일과 주말은 세지 않는다."""
    row = _row(seller, "PRODUCTION", built="2027-01-05")
    assert [step["by"] for step in row["steps"]] == ["2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04", ""]


@pytest.mark.parametrize(("built", "by", "late"), [
    ("2026-12-30", "2026-12-24", 0), ("2026-12-29", "2026-12-23", 1), ("2026-12-28", "2026-12-22", 2), ("2026-12-31", "2026-12-28", 0),
])
def test_끝나야_하는_날이_지나면_며칠_늦었는지_센다(seller, built, by, late):
    step = _now(_row(seller, "DRAWING", built=built))
    assert (step["by"], step["late"]) == (by, late)


def test_지금_단계만_늦었다고_센다(seller):
    row = _row(seller, "DRAWING", built="2026-12-24")
    assert [bool(step["late"]) for step in row["steps"]] == [False, True, False, False, False]


def test_시공일이_없으면_끝나야_하는_날도_늦음도_없다(seller):
    row = _row(seller, "DRAWING")
    assert (row["due"], row["also"], row["soon"]) == ("", [], False)
    assert {(step["by"], step["late"]) for step in row["steps"]} == {("", 0)}


# 지금 단계에 적는 글


@pytest.mark.parametrize(("stage", "more", "note"), [
    ("MEASURE", {}, "CS팀이 아직 실측일을 잡지 않았습니다."),
    ("MEASURE", {"measured": "2026-12-24"}, "오늘 실측하는 날입니다."),
    ("MEASURE", {"measured": "2026-12-28"}, "12/28(월)에 실측합니다."),
    ("MEASURE", {"measured": "2026-12-23"}, "실측일은 12/23(수)이었습니다. [실측 완료]를 아직 안 눌렀습니다."),
    ("RECEIVED", {"measured": "2026-12-23"}, "실측일은 12/23(수)이었습니다. 주문이 아직 접수 단계입니다."),
    ("MEASURE", {"columns": SELF_DONE}, "자가실측을 마쳤습니다. [실측 완료]를 아직 안 눌렀습니다."),
    ("DRAWING", {}, "도면팀이 4일째 그리고 있습니다."),
    ("DRAWING", {"stage_at": "2026-12-24T09:00"}, "도면팀이 오늘부터 그리고 있습니다."),
    ("DRAWING", arrived("2026-12-21T10:00"), "도면이 온 지 3일 됐고, 고객에게 아직 안 보냈습니다."),
    ("DRAWING", arrived("2026-12-24T10:00"), "오늘 도면이 왔고, 고객에게 아직 안 보냈습니다."),
    ("CONFIRM", {"drawing": {"status": "TRANSFERRED"}}, "도면이 와서 고객컨펌을 기다립니다."),
    ("CONFIRM", arrived("2026-12-21T10:00", status="CONFIRMED"), "고객컨펌이 끝났고, 생산으로 넘어가기를 기다립니다."),
    ("PRODUCTION", {}, "공장에서 [제작 시작]을 아직 안 눌렀습니다."),
    ("PRODUCTION", {"production": {"hold": {"active": True}}}, "생산을 보류한 주문입니다."),
    ("PRODUCTION", {"production": "옛 글"}, "공장에서 [제작 시작]을 아직 안 눌렀습니다."),
    ("CONSTRUCTION", {}, "시공만 남았습니다."),
])
def test_지금_단계에_무엇이_걸려_있는지_적는다(seller, stage, more, note):
    row = _row(seller, stage, built=FAR, **more)
    assert _now(row)["note"] == note
    assert [step["note"] for step in row["steps"] if step["state"] != "now"] == [""] * 4


@pytest.mark.parametrize(("done", "note"), [
    ((), "공장에서 만드는 중입니다."),
    (("cutting",), "공장에서 만드는 중입니다."),
    (tuple(key for key, _ in PRODUCTION_WORK_STEP_DEFS), "공장에서 다 만들었습니다."),
])
def test_공장이_시작했으면_어디까지_했는지_적는다(seller, done, note):
    steps = [{"key": key, "done": True} for key in done]
    number = put_order(seller, "PRODUCTION", built=FAR, production={"steps": steps})
    db_session.add(ProductionRun(order_id=number, status="IN_PROGRESS", is_current=True))
    db_session.commit()
    (row,) = board(seller)["builds"]
    assert _now(row)["note"] == note


def test_지난_회차만_남았으면_아직_시작하지_않은_것이다(seller):
    number = put_order(seller, "PRODUCTION", built=FAR)
    db_session.add(ProductionRun(order_id=number, status="SUPERSEDED", is_current=False))
    db_session.commit()
    (row,) = board(seller)["builds"]
    assert _now(row)["note"] == "공장에서 [제작 시작]을 아직 안 눌렀습니다."


def test_시공하는_날과_시공일이_없는_주문의_글(seller):
    assert _now(_row(seller, "CONSTRUCTION", built="2026-12-24"))["note"] == "오늘 시공합니다."
    assert _now(_row(seller, "CONSTRUCTION"))["note"] == "시공일을 잡아야 합니다."


@pytest.mark.parametrize(("moment", "note"), [
    ("2026-12-22T11:00", "고객에게 보낸 지 2일 됐습니다."), ("2026-12-24T11:00", "오늘 고객에게 보냈습니다."),
])
def test_고객에게_보냈으면_며칠_됐는지_적는다(seller, moment, note):
    number = put_order(seller, "DRAWING", built=FAR, **arrived("2026-12-21T10:00"))
    put_send(number, moment, by=seller)
    (row,) = board(seller)["builds"]
    assert _now(row)["note"] == note


def test_링크만_만들었으면_보냈다고_적지_않는다(seller):
    number = put_order(seller, "DRAWING", built=FAR, **arrived("2026-12-21T10:00"))
    put_link(number, "2026-12-22T11:00", by=seller)
    (row,) = board(seller)["builds"]
    assert _now(row)["note"] == "고객에게 줄 링크를 만든 지 2일 됐습니다."


# 이 자리에서 할 수 있는 일


@pytest.mark.parametrize(("stage", "more", "can"), [
    ("MEASURE", {"measured": "2026-12-23"}, True),
    ("MEASURE", {"measured": "2026-12-24"}, True),
    ("MEASURE", {"columns": SELF_DONE}, True),
    ("MEASURE", {}, False),
    ("MEASURE", {"measured": "2026-12-28"}, False),
    ("MEASURE", {"measured": "2026-12-23, 2026-12-28"}, False),
    ("RECEIVED", {"measured": "2026-12-23"}, False),
    ("실측", {"measured": "2026-12-23"}, False),
    ("MEASURE", {"measured": "2026-12-23", **arrived("2026-12-23T10:00")}, False),
    ("DRAWING", {"measured": "2026-12-23"}, False),
])
def test_실측을_다녀온_실측_단계_주문에만_실측_완료를_누를_수_있다(seller, stage, more, can):
    assert _row(seller, stage, built=FAR, **more)["can_measure"] is can


@pytest.mark.parametrize(("role", "team", "can"), [
    ("STAFF", "SALES", True), ("ADMIN", None, True), ("VIEWER", "SALES", False),
])
def test_보기만_하는_계정은_실측_완료도_시공일도_못_넣는다(app, role, team, can):
    user = make_seller(role=role, team=team)
    row = _row(user, "MEASURE", measured="2026-12-23")
    assert (row["can_measure"], row["can_set"]) == (can, can)


def test_시공일은_없을_때만_넣을_수_있다(seller):
    assert _row(seller, "PRODUCTION")["can_set"] is True
    assert _row(seller, "MEASURE")["can_set"] is True
    assert _row(seller, "PRODUCTION", built=FAR)["can_set"] is False


def test_실측_완료를_누르면_정말_도면_단계로_넘어간다(app, seller):
    number = _row(seller, "MEASURE", measured="2026-12-23", built=FAR)["id"]
    owner, client = seller.id, app.test_client()
    login_user(client, seller)
    answer = client.post(f"/api/orders/{number}/quest/approve", json={}).get_json()
    assert answer["success"] and answer["auto_transitioned"]
    (row,) = board(db_session.get(User, owner))["builds"]
    assert (_now(row)["key"], row["can_measure"]) == ("drawing", False)


def test_AS_로_가는_날은_고객_줄이_아니다(seller):
    doc = {**opened_as(), "schedule": {"as_visit": {"date": "2026-12-28"}}}
    put_order(seller, "COMPLETED", columns={"status": "AS_RECEIVED"}, **doc)
    data = board(seller)
    assert (data["builds"], data["unbuilt"]) == ([], [])
