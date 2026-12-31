"""출고 옆 창: 스위치를 켠 새 코드가 옛 코드와 같은 창을 그리고 같은 차례로 DB 를 읽는다."""

from __future__ import annotations

from dataclasses import replace
import datetime
from types import SimpleNamespace
from typing import Any

import pytest
from flask import render_template, template_rendered

from db import db_session
from foms.areas.ship_board.routes import sheet as new_view
from foms.areas.ship_board.service import tablet_sheet
from foms.services import asset_urls
from foms.services.construction import as_tab_access
from foms.web.shipment import dashboard as old_view
from models import Order, OrderAttachment, OrderEvent, OrderScheduleDate, ProductionRun
from tests.areas.ship_assign.both_ways import answer, first_differences, run_once
from tests.areas.ship_assign.conftest import modes  # noqa: F401 — 시험이 이름으로 받는다
from tests.areas.ship_assign.seeds import (
    DAY,
    OURS,
    OURS_2,
    OUTSOURCE,
    U1,
    U2,
    U3,
    add_order,
    add_settings,
    add_user,
    item,
)

NEXT_DAY = "2026-12-18"
DESK = ("가짜출고담당", "STAFF", "SHIPMENT")
OFFICE = ("가짜상담", "STAFF", "CS")
SALES = ("가짜영업", "STAFF", "SALES")
CREW = (OURS, "STAFF", "CONSTRUCTION")
FACES = ["", "face=pc", "face=phone"]
DRAWN = ["load_places", "load_refs", "load_lines", "load_edit", "load_size", "customer_name", "units", "units_note", "our_units",
         "item_workers", "phone_digits", "items", "workers", "construction_time", "plan_time", "site_memo", "construction_note",
         "has_as_info", "in_as_tab", "as_content", "construction_date", "is_as", "sheet_can_ack", "can_edit_shipment", "load_text",
         "item_factory"]


def _untimed(response: Any) -> Any:
    """돌릴 때마다 달라지는 걸린 시간 머리글을 뺀다."""
    for name in [name for name in response.headers.keys() if name.upper().startswith("X-FOMS-EPT-")]:
        del response.headers[name]
    return response


def _template_values(context: dict[str, Any]) -> dict[str, str]:
    """화면에 바로 보이지 않는 것까지, 템플릿이 받은 값과 주문에 붙은 값."""
    order = context["order"]
    out = {name: repr(context.get(name)) for name in DRAWN}
    out.update({f"order.{name}": repr(getattr(order, name, None))
                for name in ("load_places", "load_refs", "shipment_visible_items", "shipment_change_alerts")})
    return {**out, "phone_assign": str(context.get("phone_assign") is None)}


#: 옛 템플릿 → 그 자리의 새 템플릿. 서버를 견줄 때는 옛 코드도 새 템플릿으로 그려, 넘긴 값의 차이만 드러나게 한다.
#: 템플릿이 서로 같은지는 test_page_html · test_tablet_html · test_phone_html · test_phone_sheet_html 이 본다.
NEW_TEMPLATES = {
    "shipment/dashboard.html": "ship_board/page.html",
    "shipment/partials/dashboard_fragment.html": "ship_board/fragment.html",
    "shipment/partials/tablet_sheet.html": "ship_board/side_sheet.html",
    "shipment/partials/shipment_phone_sheet.html": "ship_board/phone_sheet.html",
    "shipment/partials/shipment_phone_drawings.html": "ship_board/phone_drawings.html",
}


def _draw_new(name: str, **values: Any) -> str:
    """옛 코드가 고른 템플릿과 짝인 새 템플릿으로 그린다."""
    return render_template(NEW_TEMPLATES[name], **values)


@pytest.fixture()
def both(client, monkeypatch, modes):  # noqa: F811 — 위에서 불러온 준비를 받는다
    """``both(씨앗, 요청, 새 코드에서 셀 것)`` 을 옛 코드와 새 코드로 돌려 같은지 보고, 새 코드가 준 답들을 준다."""
    monkeypatch.setattr(old_view, "render_template", _draw_new)

    def compare(seed, act, spy: tuple[Any, str], *, who=DESK, calls: int = 1) -> list[tuple]:
        module, name = spy
        seen: list[int] = []
        real = getattr(module, name)
        monkeypatch.setattr(module, name, lambda *a, **k: (seen.append(1), real(*a, **k))[1])
        login, role, team = who

        def planted() -> tuple[Any, int]:
            as_tab_access._CACHE.clear()  # 사용자 번호로 60초 기억하므로 앞에 돌린 것이 남는다
            asset_urls._WARNED_MISSING.clear()  # 빌드 결과가 없다는 경고는 프로세스마다 한 번만 찍힌다
            add_settings()
            return seed(), add_user(login, role=role, team=team)

        def run(ids: tuple[Any, int]) -> list[tuple]:
            with client.session_transaction() as sess:
                sess.clear()
                sess.update(user_id=ids[1], username=login, role=role)
            return [answer(_untimed(response)) for response in act(client, ids[0])]

        modes["ship_board"] = "old"
        _, old = run_once(monkeypatch, planted, run)
        assert not seen
        modes["ship_board"] = "all"
        answers, new = run_once(monkeypatch, planted, run)
        assert len(seen) == calls
        assert first_differences(old, new) == []
        monkeypatch.setattr(module, name, real)
        return answers

    return compare


@pytest.fixture()
def sheet(both):
    """창 하나를 두 코드로 열어 글자와 템플릿이 받은 값을 견주고 ``(상태, 글자)`` 를 준다."""
    def open_it(seed, query: str = "", *, who=DESK) -> tuple[int, str]:
        drawn: list[dict[str, str]] = []

        def act(client, oid) -> list:
            values: dict[str, str] = {}

            def keep(_app, template, context, **_extra) -> None:
                if "order" in context:
                    values.update(_template_values(context))

            with template_rendered.connected_to(keep, client.application):
                response = client.get(f"/erp/shipment/tablet-sheet/{oid}?{query}")
            drawn.append(values)
            return [response]

        (status, _headers, text), = both(seed, act, (new_view, "active_order"), who=who)
        assert drawn[0] == drawn[1]
        return status, text

    return open_it


def _full_order() -> int:
    """칸마다 값이 있는 시공 주문. 품목은 이틀로 나뉜다."""
    order_id = add_order(
        workers=[OURS, " ", OURS_2], items=[{**item(U1, "4410"), "construction_date": DAY}, item(U2, "2550")],
        days=(DAY, NEXT_DAY), construction_time="오후 2시", site_extra=["사다리차", " ", "현관 좁음"])
    order = db_session.get(Order, order_id)
    order.phone = "010-0000-0001 / 010-0000-0002"
    order.structured_data = {**order.structured_data, "notes": {"construction_note": " 벽 확인 "},
                             "schedule": {"construction": {"date": f"{DAY},{NEXT_DAY}", "time": " 오전 "}}}
    db_session.commit()
    return order_id


CREWS = {U1: [OURS], U2: [OUTSOURCE], U3: [OURS_2, OUTSOURCE]}


def _split_order() -> int:
    """품목마다 시공자가 갈리고 하나는 외주가 하는 주문."""
    return add_order(workers=[OURS, OUTSOURCE, OURS_2], item_workers=CREWS)


def _as_order(workers: tuple[str, ...] = (OURS,)) -> int:
    """그날 AS 를 가는 주문."""
    order_id = add_order(workers=list(workers), status="AS_RECEIVED", days=("2026-11-02",))
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "shipment": {**order.structured_data["shipment"], "as_content": "문 처짐"},
                             "schedule": {"construction": {"date": "2026-11-02"}, "as_visit": {"date": DAY, "type": "AS"}}}
    db_session.add(OrderScheduleDate(order_id=order_id, kind="as_visit", date=DAY, source="test"))
    db_session.commit()
    return order_id


def _with_shipment(order_id: int, **values: Any) -> int:
    """이미 넣은 주문의 출고 칸 값을 바꾼다."""
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "shipment": {**order.structured_data["shipment"], **values}}
    db_session.commit()
    return order_id


def _making(run: bool) -> int:
    """공장에서 만드는 중인 주문. ``run`` 이면 생산 회차도 열려 있다."""
    order_id = add_order(status="PRODUCTION")
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "workflow": {"stage": "PRODUCTION"}}
    order.erp_stage_code = "PRODUCTION"
    if run:
        db_session.add(ProductionRun(id="00000000-0000-4000-8000-0000000000aa", order_id=order_id, status="IN_PROGRESS",
                                     is_current=True))
    db_session.commit()
    return order_id


def _with_drawing() -> int:
    order_id = add_order()
    db_session.add(OrderAttachment(order_id=order_id, filename="가짜도면.png", file_type="image", file_size=10,
                                   storage_key="fake/drawing.png", category="drawing"))
    db_session.commit()
    return order_id


@pytest.mark.parametrize("who", [DESK, OFFICE, SALES, CREW, ("가짜구경", "VIEWER", "SHIPMENT")])
@pytest.mark.parametrize("face", FACES)
@pytest.mark.parametrize("seed", [_full_order, _split_order, _as_order])
def test_기기와_사람마다_같은_창(sheet, seed, face, who) -> None:
    status, text = sheet(seed, f"date={DAY}&{face}", who=who)
    assert status == 200
    assert "가짜손님" in text


@pytest.mark.parametrize("seed", [
    lambda: add_order(workers=[OUTSOURCE]),
    lambda: add_order(workers=[]),
    lambda: add_order(items=[]),
    lambda: add_order(days=()),
    lambda: add_order(status="PRODUCTION", document={"workflow": {"stage": "PRODUCTION"}, "items": [item(U1)],
                                                     "schedule": {"construction": {"date": DAY}}}),
    lambda: _as_order((OUTSOURCE,)),
    lambda: _with_shipment(_as_order(), construction_workers=[OURS, OUTSOURCE], item_workers=CREWS),
    lambda: add_order(workers=[OURS, OUTSOURCE], items=[item(U1, "0"), item(U2, "2550")],
                      item_workers={U1: [OURS], U2: [OUTSOURCE]}),
    lambda: add_order(workers=[None, 7, OURS]),
    lambda: _with_shipment(add_order(), construction_workers=None),
    lambda: add_order(as_content="지난 문 처짐"),
    lambda: add_order(document={"items": [item(U1)], "schedule": {"construction": {"date": DAY, "time": 14}}}),
    lambda: add_order(document={"items": [item(U1)], "schedule": {"construction": {"date": f" {DAY} , {NEXT_DAY}"}}}),
])
@pytest.mark.parametrize("face", FACES)
def test_비거나_별도인_주문도_같다(sheet, seed, face) -> None:
    assert sheet(seed, face)[0] == 200


def _status_only_as() -> int:
    """상태만 AS 로 바뀌어 AS 탭에는 없는 주문."""
    order_id = _as_order()
    db_session.get(Order, order_id).as_axis_status = None
    db_session.commit()
    return order_id


@pytest.mark.parametrize("face", ["", "face=pc"])
@pytest.mark.parametrize("seed, asks_log", [(_as_order, True), (_status_only_as, False)])
def test_AS_탭에_있는_주문만_기록을_부른다(sheet, seed, asks_log, face) -> None:
    _status, text = sheet(seed, face)
    assert ("data-ship-as-log-url" in text) is asks_log


@pytest.mark.parametrize("asked, both_items", [
    ("", True), (DAY, True), (NEXT_DAY, False), (" 2026-12-18 ", False), ("2026-1218", True), ("2026/12/18", True),
    ("2026-12/18", True), ("2026/12-18", True), ("2026-12-180", True),
])
def test_날짜_꼴이_아니면_첫_시공일을_본다(sheet, asked, both_items) -> None:
    _status, text = sheet(_full_order, f"date={asked}")
    assert ("가짜장4410" in text) is both_items


@pytest.mark.parametrize("who", [DESK, CREW])
def test_도면_조각만_받는다(sheet, who) -> None:
    status, text = sheet(_with_drawing, f"face=phone&part=drawings&date={DAY}T00:00", who=who)
    assert status == 200
    assert "ship-ph-sheet" not in text


def test_휴대폰이_아니면_도면_조각이_아니라_창을_받는다(sheet) -> None:
    assert "가짜손님" in sheet(_with_drawing, "part=drawings")[1]


def test_껍데기가_부른_창은_조각_머리글을_단다(both) -> None:
    (status, headers, _text), = both(
        _full_order, lambda client, oid: [client.get(f"/erp/shipment/tablet-sheet/{oid}?foms_shell=fragment", headers={"X-FOMS-ERP-SHELL": "1"})],
        (new_view, "active_order"))
    assert status == 200
    assert "etag" in str(headers).lower()


def _deleted() -> int:
    order_id = add_order()
    db_session.get(Order, order_id).deleted_at = "2026-12-10 00:00:00"
    db_session.commit()
    return order_id


@pytest.mark.parametrize("seed", [_deleted, lambda: 987])
def test_없는_주문은_404(sheet, seed) -> None:
    assert sheet(seed)[0] == 404


def test_프리랜서는_상차를_못_고친다(sheet, monkeypatch) -> None:
    editable = sheet(_full_order, "face=pc")
    for module in (old_view, tablet_sheet):
        monkeypatch.setattr(module, "is_list_freelancer", lambda _user: True)
    assert sheet(_full_order, "face=pc") != editable


def _moved_order() -> int:
    """시공일이 바뀐 것을 아직 확인하지 않은 주문."""
    order_id = add_order()
    db_session.add(OrderEvent(order_id=order_id, event_type="CONSTRUCTION_DATE_CHANGED",
                              payload={"from": "2026-12-15", "to": DAY, "source": "test"}))
    db_session.commit()
    return order_id


@pytest.mark.parametrize("who, can_check", [(OFFICE, True), (DESK, False), (CREW, False),
                                            (("가짜시공관리", "ADMIN", "CONSTRUCTION"), False)])
@pytest.mark.parametrize("face", FACES)
def test_바뀐_시공일은_주문을_고치는_사람만_확인할_수_있다(sheet, face, who, can_check) -> None:
    text = sheet(_moved_order, face, who=who)[1]
    assert "erp-ship-change" in text
    assert ("js-shipment-change-ack" in text) is can_check


@pytest.mark.parametrize("mine", [True, False])
def test_내가_확인한_시공일_변경만_사라진다(both, mine) -> None:
    def act(client, order_id: int) -> list:
        with client.session_transaction() as sess:
            me = sess["user_id"]
        db_session.add(OrderEvent(order_id=order_id, event_type="SHIPMENT_CHANGE_ACK", payload={},
                                  created_by_user_id=me if mine else add_user("가짜동료", team="CS"),
                                  created_at=datetime.datetime(2100, 1, 1)))
        db_session.commit()
        return [client.get(f"/erp/shipment/tablet-sheet/{order_id}")]

    (status, _headers, text), = both(_moved_order, act, (new_view, "active_order"), who=OFFICE)
    assert status == 200
    assert ("js-shipment-change-ack" in text) is not mine


@pytest.mark.parametrize("raw, digits", [
    ("010-0000-0001 / 010-0000-0002", "01000000001"), ("010-0000-0001,02-000", "01000000001"), (None, ""), ("없음", ""),
    (1000000001, "1000000001"),
])
def test_전화는_첫_번호의_숫자만(raw, digits) -> None:
    assert tablet_sheet._first_phone_digits(raw) == digits



def test_갈린_주문은_우리_몫과_별도_몫을_나눠_적는다(sheet) -> None:
    text = sheet(_split_order, f"date={DAY}")[1]
    assert "(우리 17.7 · 별도 8.5)" in text
    assert "품목마다 달라요" in text


def test_품목_수가_맞지_않으면_품목_시공자를_안_보인다(app, monkeypatch) -> None:
    def names(_ids: Any) -> list:
        order = db_session.get(Order, _ids)
        day = tablet_sheet.open_sheet_day(db_session, order, None, face=None, asked_date=DAY)
        return [tablet_sheet._item_workers(d) for d in (day, replace(day, items=day.items[:-1]), replace(day, is_as=True))]

    def planted() -> int:
        add_settings()
        return _split_order()

    (matched, short, visit), _log = run_once(monkeypatch, planted, names)
    assert matched[1] == [(OUTSOURCE, "outsource", "외주 시공")]
    assert matched[0] == [(OURS, "", "")]
    assert (short, visit) == (None, None)


@pytest.mark.parametrize("who", [DESK, SALES])
@pytest.mark.parametrize("run", [True, False])
@pytest.mark.parametrize("face", FACES)
def test_만드는_중이면_생산_회차를_옛것만큼만_읽는다(sheet, face, run, who) -> None:
    text = sheet(lambda: _making(run), face, who=who)[1]
    assert ("제작 대기" in text) is (bool(face) and not run)


def _shared_drawings() -> int:
    """품목마다 시공자가 다르고 도면도 품목마다 한 장씩인 주문."""
    order_id = _split_order()
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "drawing_current_files": [
        {"key": f"fake/{name}.png", "filename": f"{name}.png", "item_uids": [uid]} for name, uid in (("first", U1), ("second", U2))]}
    db_session.add_all([OrderAttachment(order_id=order_id, filename=f"{name}.png", file_type="image", file_size=10,
                                        storage_key=f"fake/{name}.png", category="drawing") for name in ("first", "second")])
    db_session.commit()
    return order_id


@pytest.mark.parametrize("who, sees_other", [(DESK, True), (OFFICE, True), (CREW, False)])
@pytest.mark.parametrize("part", ["&part=drawings", ""])
def test_시공팀은_그날_제_품목_도면만_받는다(sheet, part, who, sees_other) -> None:
    text = sheet(_shared_drawings, f"face=phone{part}&date={DAY}T00:00", who=who)[1]
    if part:
        assert "first.png" in text
        assert ("second.png" in text) is sees_other


@pytest.mark.parametrize(("team", "manager", "crew", "mine"), [
    ("SALES", "가짜영업", "", True),
    (" measure ", "가짜영업", "", True),
    ("SALES", "가짜다른영업", "", False),
    ("SALES", "", "가짜영업", False),
    ("CS", "가짜영업", "", False),
    ("SHIPMENT", "가짜영업", "", False),
    ("", "가짜영업", "", False),
    (None, "가짜영업", "", False),
])
def test_할_일_줄은_그_주문_영업에게만_보인다(app, team, manager, crew, mine) -> None:
    order = SimpleNamespace(id=1, manager_name=manager, structured_data={"shipment": {"construction_workers": [crew]}})
    user = SimpleNamespace(id=7, name="가짜영업", username="fake-sales", role="STAFF", team=team)
    assert new_view._sales_owner(order, user) is old_view._sales_owner(order, user) is mine
