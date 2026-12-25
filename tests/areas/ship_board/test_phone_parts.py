"""휴대폰 출고 화면과 세부 창 조각: 옛 코드와 같은 화면을 그리고 같은 차례로 DB 를 읽는다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest
from flask import url_for

from db import db_session
from foms.areas.ship_board.routes import page
from foms.areas.ship_board.service import page_parts, phone_sheet, phone_view
from foms.areas.ship_board.service.phone_scope import PhoneScope
from foms.services.production import inspect_photos
from foms.web.shipment import dashboard as old_page
from foms.web.shipment import phone_sheet as old_sheet
from foms.web.shipment import phone_view as old_view
from models import Order, PartnerOrg, ProductionInspectPhoto
from tests.areas.ship_assign.conftest import modes  # noqa: F401 — both 가 이름으로 받는다
from tests.areas.ship_assign.seeds import DAY, OURS, OURS_2, OUTSOURCE, U1, add_order, item
from tests.areas.ship_board.test_tablet_sheet import (
    CREW,
    DESK,
    SALES,
    both,  # noqa: F401 — 시험이 이름으로 받는다
)

TODAY = datetime.date(2026, 12, 16)
SHELL = {"X-FOMS-ERP-SHELL": "1"}


def _partner_order(hope: str, **columns: Any) -> int:
    """시공일 없이 희망일만 있는 협력사 주문."""
    org = db_session.query(PartnerOrg).filter_by(name="가짜협력사").first()
    if org is None:
        org = PartnerOrg(name="가짜협력사")
        db_session.add(org)
        db_session.flush()
    return add_order(status="DRAWING", days=(), columns={"partner_org_id": org.id, **columns}, document={
        "parties": {"manager": {"name": "가짜영업"}}, "workflow": {"stage": "DRAWING"}, "items": [item(U1)],
        "partner_intake": {"requested_construction": {"date": hope, "time": "오전"}}})


def _board() -> None:
    """이틀에 걸친 줄들. 별도 시공 · 패킹 · 협력사 희망일이 하나씩 있다."""
    add_order(workers=[OURS], packing={"items": [{"key": "item0_body", "label": "가짜", "checked": True, "factory": 2}]})
    add_order(workers=[OURS, OURS_2], days=("2026-12-16", DAY))
    add_order(workers=[OUTSOURCE], days=("2026-12-16",))
    add_order(workers=[], days=("2026-12-01",))
    _partner_order("2026-12-18")


@pytest.fixture()
def phone(both, monkeypatch):  # noqa: F811 — 위에서 불러온 준비를 받는다
    """휴대폰 껍데기로 출고 화면을 두 코드로 열어 견주고 글자를 준다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "1")

    def open_it(seed, query: str = "", *, who=DESK, calls: int = 1) -> str:
        (status, _headers, text), = both(seed, lambda client, _: [client.get(f"/erp/shipment?{query}", headers=SHELL)],
                                         (page, "build_ship_phone"), who=who, calls=calls)
        assert status == 200
        return text

    return open_it


@pytest.mark.parametrize("who", [DESK, SALES, CREW])
@pytest.mark.parametrize("query", [
    "", f"date={DAY}", "ship_view=mine", "ship_view=all", "q=가짜손님", "q=가짜손님&ship_view=mine", "q=없는말",
    f"date_from=2026-12-16&date_to={DAY}", "mine=1",
])
@pytest.mark.parametrize("seed", [_board, lambda: None])
def test_휴대폰_화면은_옛것과_같다(phone, seed, query, who) -> None:
    assert "data-ship-ph" in phone(seed, query, who=who)


def test_표만_받는_요청은_새_화면을_안_그린다(phone) -> None:
    phone(_board, "ship_pc_table=1", calls=0)


@pytest.mark.parametrize("asked", [False, True])
def test_새_화면을_그릴_요청인가(app, monkeypatch, asked) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "7")
    for user in (SimpleNamespace(id=7), SimpleNamespace(id=8), None):
        with app.test_request_context("/erp/shipment" + ("?ship_pc_table=1" if asked else "")):
            assert page_parts._ship_phone_v2_on(user, pc_table_only=asked) == old_page._ship_phone_v2_on(user)


@pytest.mark.parametrize("cookies, shown", [("foms_ptr=fine; foms_vw=wide", False), ("foms_ptr=fine; foms_vw=narrow", True)])
def test_넓은_PC_창은_새_화면을_안_그린다(app, monkeypatch, cookies, shown) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "7")
    user = SimpleNamespace(id=7)
    with app.test_request_context("/erp/shipment", headers={"Cookie": cookies}):
        assert page_parts._ship_phone_v2_on(user, pc_table_only=False) is shown
        assert old_page._ship_phone_v2_on(user) is shown


def _row(order_id: int, **sd: Any) -> Order:
    row = Order(id=order_id, is_erp_order=True, customer_name="가짜손님", manager_name="가짜영업", status="CONSTRUCTION",
                structured_data={"items": [item(U1)], "schedule": {"construction": {"date": DAY}}, **sd})
    row.shipment_visible_items = row.structured_data["items"]
    return row


def _built(module: Any, **changed: Any) -> tuple[dict, list]:
    """한 모듈의 ``build_ship_phone`` 을 불러 ``(화면 자료, 미리 실은 주문 번호들)`` 을 준다."""
    loaded: list = []
    values = {"rows": [_row(1), _row(2)], "search_q": "", "selected_date": DAY, "date_range": None, "today": TODAY,
              "worker_settings": [{"name": OURS, "capacity": 30}], "settings": {}, "sep_map": {}, "known": None,
              "preload": lambda orders: loaded.append([o.id for o in orders]), **changed}
    return module.build_ship_phone(**values), loaded


@pytest.mark.parametrize("count", [0, 3, phone_view.SEARCH_LIMIT - 1, phone_view.SEARCH_LIMIT])
@pytest.mark.parametrize("mine_user", [None, SimpleNamespace(id=1, name="가짜영업", username="fake", team="SALES", role="STAFF"),
                                       SimpleNamespace(id=2, name="가짜남", username="other", team="SALES", role="STAFF")])
def test_검색은_상한까지_찼는지를_거르기_전에_본다(app, count, mine_user) -> None:
    def search() -> list:
        rows = [_row(n) for n in range(1, count + 1)]
        return [(row, DAY) for row in rows] if count != 3 else [(rows[0], DAY), (rows[0], "2026-12-18"), (rows[1], DAY)]

    new = _built(phone_view, search_q="가짜", search=search, mine_user=mine_user)
    old = _built(old_view, search_q="가짜", search=search, mine_user=mine_user)
    assert new == old
    assert new[0]["mode"] == "search"
    assert new[0]["capped"] is (count == phone_view.SEARCH_LIMIT)


@pytest.mark.parametrize("changed", [
    {}, {"date_range": (DAY, "2026-12-20")}, {"search_q": "가짜"}, {"search": list}, {"rows": []},
    {"search_q": "가짜", "search": list, "preload": None},
    {"scope": PhoneScope(view="mine", tabs=True, mine_only=True, keep={"ship_view": "mine"})},
    {"scope": PhoneScope(view="mine", tabs=True, mine_only=True), "date_range": ("2026-12-16", "2026-12-29")},
    {"scope": PhoneScope(view="mine", tabs=True, mine_only=True), "date_range": ("2026-12-16", "2026-12-29"), "marked": True},
    {"marked": True},
])
def test_화면_고르기는_옛것과_같다(app, changed) -> None:
    changed = dict(changed)
    marked = changed.pop("marked", False)

    def built(module: Any) -> tuple[dict, list]:
        late = _row(9)
        if marked:
            late.shipment_item_factory = ["2공장"]
            changed.update(rows=[_row(1)], pending=[(late, "2026-12-18")])
        return _built(module, **changed)

    assert built(phone_view) == built(old_view)


def _crewed(order_id: int, worker: str) -> Order:
    """시공자가 정해진 줄."""
    row = _row(order_id)
    row.structured_data = {**row.structured_data, "shipment": {"construction_workers": [worker]}}
    return row


def test_쉬는_날은_보는_날로_가린다(app) -> None:
    changed = {"rows": [_crewed(1, OURS)], "worker_settings": [{"name": OURS, "capacity": 30, "off_dates": [DAY]}]}
    new, old = _built(phone_view, **changed), _built(old_view, **changed)
    assert new == old
    assert [p["off"] for p in new[0]["people"] if p["name"] == OURS] == [True]


CARDS: list[dict[str, Any]] = [
    {},
    {"current_quest": {"approve_blocked_reason": "안 막힘"}},
    {"current_quest": {"title": "가짜", "approve_label": "넘기기", "can_assignee_approve": True, "approve_blocked": True}},
    {"stage_code": "DRAWING", "current_quest": {"approve_blocked": True}},
    {"current_quest": {"is_done": True, "can_retransition": True, "approve_blocked": True}},
    {"current_quest": {"title": "가짜", "approve_label": "넘기기", "can_assignee_approve": True}},
    {"current_quest": {"title": "가짜", "approve_label": "넘기기", "approvable_teams": ["CS"], "approve_blocked": True,
                       "approve_blocked_reason": "막힘"}},
    {"current_quest": {"title": "가짜", "approve_label": "넘기기", "all_approved": True, "can_assignee_approve": True}},
    {"stage_code": "DRAWING"},
    {"stage": "도면", "current_quest": {"approve_blocked": True, "approve_blocked_reason": "막힘"}},
    {"board_state": {"link_endpoint": phone_sheet._DRAWING_WORKBENCH, "link_label": "고치기", "title": "다시 그리기"}},
    {"board_state": {"link_endpoint": phone_sheet._DRAWING_WORKBENCH}},
    {"board_state": {"link_endpoint": "x"}, "current_quest": {"is_done": True, "can_retransition": True}},
    {"current_quest": {"is_done": True, "can_retransition": True, "retransition_label": "다시 넘기기"}},
    {"current_quest": {"is_done": True, "can_retransition": True}},
    {"current_quest": {"approve_blocked": True, "approve_blocked_reason": "막힘"}},
]


@pytest.mark.parametrize("card", CARDS)
def test_할_일_단추는_옛것과_같다(app, card) -> None:
    with app.test_request_context():
        assert phone_sheet._todo(card, 5, "/d", url_for) == old_sheet._todo(card, 5, "/d")


def test_도면_창구_주소는_넘겨받은_함수로_만든다() -> None:
    todo = phone_sheet._todo({"stage_code": "DRAWING"}, 5, "/d", lambda endpoint, **values: f"{endpoint}|{values}")
    assert todo["href"] == f"{phone_sheet._DRAWING_WORKBENCH}|{{'order_id': 5}}"


@pytest.mark.parametrize("sep, is_as, expected", [
    (SimpleNamespace(badges=[("outsource", "외주"), ("load", "상차")], load_mark="상차 12/1", separate=True), False,
     {"badges": [("load", "상차")], "load_mark": "상차 12/1", "separate": True}),
    (SimpleNamespace(badges=None, load_mark=None, separate=True), True, {"badges": [], "load_mark": None, "separate": False}),
    (None, False, {"badges": [], "load_mark": None, "separate": False}),
])
def test_별도_시공_배지(sep, is_as, expected) -> None:
    assert phone_sheet._separate_view(sep, is_as) == expected


@pytest.mark.parametrize("urgent, paid, hope", [(True, False, ""), (False, True, "2026-12-18")])
@pytest.mark.parametrize("who", [DESK, SALES, CREW])
def test_세부_창_머리와_검수_사진은_옛것과_같다(both, urgent, paid, hope, who) -> None:  # noqa: F811
    from foms.areas.ship_board.routes import sheet

    def seed() -> int:
        order_id = _partner_order(hope) if hope else add_order()
        order = db_session.get(Order, order_id)
        order.structured_data = {**order.structured_data, "flags": {"urgent": urgent}, "payment": {"balance_confirmed": paid},
                                 "parties": {**order.structured_data["parties"], "orderer": {"name": "가짜대리점"}}}
        card = inspect_photos.order_entry()
        db_session.add(ProductionInspectPhoto(
            order_id=order_id, drawing_ident=inspect_photos.fix_ident(card), drawing_key=card["key"], factory=1,
            storage_key="fake/photo.jpg", filename="photo.jpg", file_size=1, created_at=datetime.datetime(2026, 12, 15)))
        db_session.commit()
        return order_id

    (status, _headers, text), = both(
        seed, lambda client, oid: [client.get(f"/erp/shipment/tablet-sheet/{oid}?face=phone")], (sheet, "active_order"), who=who)
    assert status == 200
    assert "ship-ph-sheet" in text
    assert "공장 검수 사진 1장" in text
    assert ("잔금 완료" in text) is (paid and who is not CREW)
