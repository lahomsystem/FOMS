"""출고 일정판 주소: 옛 함수와 새 함수가 템플릿에 같은 값을 넘기고, 같은 차례로 DB 와 캐시를 읽는다."""

from __future__ import annotations

import datetime
from dataclasses import fields, is_dataclass
from types import SimpleNamespace
from typing import Any, Callable

import pytest

from db import db_session
from foms.areas.ship_board.routes import page
from foms.areas.ship_board.service import phone_view
from foms.areas.ship_recommend.service.targets import SHREC_SOURCE
from foms.services.common.ept_b7_profile import HEADER_ROUTE
from foms.services.common import dashboard_cache
from foms.services.erp_shipment_settings import save_erp_shipment_settings
from foms.services.sales_commission.settings import load_settings, save_freelancer
from foms.web.shipment import dashboard as old_page
from models import (
    Order,
    OrderEvent,
    OrderFreelancerLink,
    OrderScheduleDate,
    PartnerOrg,
    PartnerStatement,
    User,
)
from tests.areas.ship_assign.conftest import modes  # noqa: F401 — both 가 이름으로 받는다
from tests.areas.ship_assign.seeds import DAY, OURS, OURS_2, OUTSOURCE, SETTINGS, U1, U2, add_order, item
from tests.areas.ship_board.test_list_download import _parts
from tests.areas.ship_board.test_phone_parts import SHELL, _partner_order
from tests.areas.ship_board.test_tablet_sheet import (
    NEW_TEMPLATES,
    CREW,
    CREWS,
    DESK,
    OFFICE,
    SALES,
    _moved_order,
    both,  # noqa: F401 — 시험이 이름으로 받는다
)

TODAY, NEXT_DAY, FAR_DAY, PAST_DAY = "2026-12-16", "2026-12-18", "2027-01-05", "2026-12-10"
#: 패널의 끝 날과 그다음 날.
LAST_DAY, AFTER_PANEL = "2026-12-30", "2026-12-31"
#: 화면이 스스로 알리는 (누르는 법, 너비) 쿠키.
WIDE, NARROW = ("fine", "wide"), ("coarse", "narrow")
INSTALLER_AT_DESK = (OURS, "STAFF", "SHIPMENT")
VIEWER = ("가짜손님만봄", "VIEWER", "CS")
QUERIES = [
    "", f"date={DAY}", f"date={TODAY}", f"date={NEXT_DAY}", f"date={LAST_DAY}", f"date={AFTER_PANEL}", f"date={PAST_DAY}",
    f"date={FAR_DAY}", f"date_from={TODAY}&date_to={LAST_DAY}", f"date_from={PAST_DAY}&date_to={DAY}",
    f"date_from={DAY}&date_to={AFTER_PANEL}", f"date={DAY}&date_from={DAY}&date_to={NEXT_DAY}",
    "mine=1", f"mine=1&date={PAST_DAY}", f"mine=1&date={FAR_DAY}", "q=가짜손님",
    "q=먼손님", "q=지난손님", "q=희망손님", "q=없는말", "q=+", f"q=가짜손님&date={DAY}",
    f"q=가짜손님&date_from={TODAY}&date_to={FAR_DAY}", "q=가짜손님&mine=1", f"partner_org=1&date={DAY}",
    f"partner_org=all&date={DAY}", "ship_view=mine", f"ship_view=all&date={DAY}", f"ship_pc_table=1&date={DAY}&q=가짜손님",
]


class _Memory:
    """캐시 노릇을 하는 사전. 담은 것의 이름 · 시간 · 값을 차례로 적는다."""

    def __init__(self) -> None:
        self.kept: dict[str, Any] = {}
        self.written: list[tuple[str, int, Any]] = []

    def get(self, name: str) -> Any:
        return self.kept.get(name)

    def set(self, name: str, value: Any, nx: bool = False, ex: int | None = None) -> bool:
        if nx and name in self.kept:
            return False
        self.kept[name] = value
        return True

    def setex(self, name: str, seconds: int, value: Any) -> None:
        self.kept[name] = value
        self.written.append((name, seconds, value))

    def delete(self, *names: str) -> int:
        return sum(self.kept.pop(name, None) is not None for name in names)


def _plain(value: Any, inside: bool = False) -> Any:
    """넘긴 값을 견줄 수 있는 글로 푼다. 주문은 붙은 값까지 모두 편다."""
    if hasattr(value, "_sa_instance_state"):
        kind, own = type(value).__name__, {k: v for k, v in vars(value).items() if k != "_sa_instance_state"}
        return (kind, own.get("id")) if inside and kind == "Order" else (kind, _plain(dict(sorted(own.items())), True))
    if is_dataclass(value):
        return type(value).__name__, [(f.name, _plain(getattr(value, f.name), inside)) for f in fields(value)]
    if isinstance(value, dict):
        return [(_plain(k, True), _plain(v, inside)) for k, v in value.items()]
    if isinstance(value, (set, frozenset)):
        return "set", sorted(repr(_plain(v, True)) for v in value)
    if isinstance(value, (list, tuple)):
        return [_plain(v, inside) for v in value]
    return repr(value)


def _named(day: str, name: str, **changed: Any) -> int:
    """``day`` 에 시공하는, 손님 이름이 ``name`` 인 주문."""
    order_id = add_order(days=(day,), **changed)
    order = db_session.get(Order, order_id)
    order.customer_name = name
    order.structured_data = {**order.structured_data, "parties": {"manager": {"name": "딴담당"}, "customer": {"name": name}}}
    db_session.commit()
    return order_id


def _change(order_id: int, **parts: Any) -> int:
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, **parts}
    db_session.commit()
    return order_id


def _as_visit(day: str, construction: str, **shipment: Any) -> int:
    """``day`` 에 AS 를 가는 주문. 시공은 ``construction`` 에 했고, [AS 추천]으로 넣었다."""
    picked = {"source": SHREC_SOURCE, "shipment_order_id": 1, "as_info_id": 1, "applied_date": day}
    return _change(add_order(workers=[OURS], status="AS_RECEIVED", days=(construction,), as_content="문 처짐", **shipment),
                   schedule={"construction": {"date": construction}, "as_visit": {"date": day, "type": "AS", "shipment_recommendation": picked}},
                   shipment={"construction_workers": [OURS], "as_content": "문 처짐", **shipment})


def _hoped_order(day: str, **shipment: Any) -> int:
    """도면 단계라 희망일로 날에 세는 협력사 주문."""
    order_id = _partner_order(day)
    db_session.get(Order, order_id).erp_stage_code = "DRAWING"
    return _change(order_id, shipment=shipment)


def _crowd() -> list[int]:
    """갈래마다 하나씩 있는 주문들."""
    ids = [
        _moved_order(),
        add_order(workers=[OURS, " ", OURS_2], days=(DAY, NEXT_DAY),
                  items=[{**item(U1, "4410"), "construction_date": DAY}, {**item(U2, "2550"), "construction_date": NEXT_DAY}]),
        add_order(workers=[OUTSOURCE], days=(TODAY,)),
        add_order(workers=[OURS, OUTSOURCE, OURS_2], item_workers=CREWS),
        _as_visit(DAY, "2026-11-02", as_seq={"date": DAY, "n": 2}),
        _as_visit(NEXT_DAY, "2026-11-02", sales_delivery=True),
        add_order(days=(LAST_DAY,)),
        add_order(days=(AFTER_PANEL,)),
        _named(FAR_DAY, "먼손님"),
        _named(PAST_DAY, "지난손님", workers=[OURS]),
        add_order(workers=[], days=(PAST_DAY, FAR_DAY)),
    ]
    paper_only = _as_visit(DAY, NEXT_DAY, as_seq={"date": DAY, "n": 1})
    db_session.query(OrderScheduleDate).filter_by(order_id=paper_only, date=DAY).delete()
    hoped = [_hoped_order(DAY), _hoped_order(FAR_DAY), _hoped_order(PAST_DAY),
             _hoped_order(NEXT_DAY, construction_workers=[OUTSOURCE]), _hoped_order(NEXT_DAY, construction_workers=[OURS])]
    db_session.get(Order, hoped[0]).customer_name = "희망손님"
    org = db_session.query(PartnerOrg).one().id
    unpaid = add_order(columns={"partner_org_id": org})
    db_session.add(PartnerStatement(partner_org_id=org, order_id=unpaid, status="ISSUED", total=1000))
    db_session.commit()
    return [*ids, paper_only, *hoped, unpaid]


def _remake() -> int:
    """다시 만든 장을 달러 내일 가는 주문. 처음 시공은 지난날이다."""
    cycle = {"cycle_id": "c1", "no": 1, "status": "MADE", "visit": {"date": DAY, "time": "오전", "workers": [OURS_2]},
             "items": [{"uid": U1, "name": "가짜장"}], "first_installers": {"workers": [OURS_2]}}
    order_id = add_order(days=(PAST_DAY,), columns={"remake_status": "MADE"})
    return _change(order_id, remake={"current_cycle_id": "c1", "cycles": [cycle]})


def _odd_ones() -> None:
    """설정 차례가 뒤섞이고 칸이 빈 주문들. 희망일은 늦은 날이 먼저 들어왔다."""
    save_erp_shipment_settings({**SETTINGS, "as_technicians": [OURS_2, "가짜기사"], "separate_installers": [
        {"name": "하외주", "kind": "outsource"}, {"name": "가외주", "kind": "outsource"}]})
    _hoped_order(NEXT_DAY)
    for day in (DAY, FAR_DAY):
        hoped_and_visited = _hoped_order(day)
        _change(hoped_and_visited, schedule={"as_visit": {"date": day, "type": "AS"}})
        db_session.get(Order, hoped_and_visited).status = "AS_RECEIVED"
        db_session.commit()
        _stand_on(hoped_and_visited, "as_visit", day)
        for crew in (["모르는이", OURS], ["가외주", OURS_2], [None, f" {OURS} "]):
            add_order(workers=crew, days=(day,))
        for document in ({"items": [item(U1)]}, None):
            order = db_session.get(Order, add_order(days=(day,)))
            order.manager_name, order.structured_data = None, document
            db_session.commit()
            _stand_on(order.id, "construction", day)
    for _ in range(2):
        db_session.get(Order, _hoped_order(DAY)).status = "AS_RECEIVED"
    add_order(workers=["가외주"], days=(PAST_DAY,), columns={"is_regional": True, "shipping_scheduled_date": PAST_DAY})
    db_session.commit()


def _stand_on(order_id: int, kind: str, day: str) -> None:
    """주문이 ``day`` 에 서게 일정 줄을 둔다. 문서를 바꿀 때 이미 생겼으면 그대로 둔다."""
    if not db_session.query(OrderScheduleDate).filter_by(order_id=order_id, date=day).count():
        db_session.add(OrderScheduleDate(order_id=order_id, kind=kind, date=day, source="test"))
        db_session.commit()


def _hire_freelancer(user_id: int, order_ids: list[int]) -> None:
    """보는 사람을 프리랜서로 정하고 주문을 잇는다."""
    save_freelancer(db_session, user_id, {"match_name": "가짜프리", "start_month": "2020-01", "tax_type": "NONE", "active": True},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.add_all(OrderFreelancerLink(order_id=oid, user_id=user_id, relation="CREATOR") for oid in order_ids)
    db_session.commit()


@pytest.fixture()
def board(both, monkeypatch):  # noqa: F811 — 위에서 불러온 준비를 받는다
    """일정판을 두 코드로 열어 넘긴 값 · 캐시 · 답을 견주고, 새 코드의 ``(답, 넘긴 값, 캐시)`` 를 준다."""
    runs: list[SimpleNamespace] = []

    def listen(module: Any) -> None:
        draw = module.render_template

        def keep(template: str, **given: Any) -> str:
            runs[-1].drawn.append((template, {name: _plain(value) for name, value in given.items()}))
            runs[-1].given = given
            return draw(template, **given)

        monkeypatch.setattr(module, "render_template", keep)

    def listen_phone(module: Any) -> None:
        build = module.build_ship_phone

        def keep(**given: Any) -> Any:
            runs[-1].drawn.append(("휴대폰", {name: _plain(value) for name, value in given.items() if not callable(value)}))
            return build(**given)

        monkeypatch.setattr(module, "build_ship_phone", keep)

    def open_it(query: str = "", *, seed: Callable[[], Any] = _crowd, who=DESK, screen: tuple[str, str] | None = None,
                before: Callable[[int, Any], None] | None = None, times: int = 1, calls: int | None = None,
                fragment: bool = False) -> SimpleNamespace:
        def act(client, planted) -> list:
            memory = _Memory()
            runs.append(SimpleNamespace(drawn=[], given={}, books=[], heads=[], notes=[], memory=memory, ids=planted))
            monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", lambda: memory)
            monkeypatch.setattr(dashboard_cache.logger, "info", lambda _text, *told: runs[-1].notes.append(told[:2]))
            if before:
                with client.session_transaction() as sess:
                    user_id = sess["user_id"]
                before(user_id, planted)
            for name, value in zip(("foms_ptr", "foms_vw"), screen or ()):
                client.set_cookie(name, value)
            address = f"/erp/shipment?{query}" + ("&foms_shell=fragment" if fragment else "")
            answers = [client.get(address, headers=SHELL if fragment else {}) for _ in range(times)]
            for answer in answers:
                heads = answer.headers      # 걸린 시간은 돌릴 때마다 다르니 머리글 이름과 화면 이름만 견준다.
                runs[-1].heads.append((sorted(heads.keys()), heads.get(HEADER_ROUTE)))
                if "spreadsheetml" in answer.mimetype:   # 압축 파일이라 글로 못 푼다. 칸 내용은 여기서 적어 둔다.
                    runs[-1].books.append(_parts(answer.data))
                    answer.set_data(b"")
            return answers

        answers = both(seed, act, (page, "build_panel"), who=who, calls=times if calls is None else calls)
        old, new = runs[-2:]
        assert [template for template, _ in new.drawn] == [NEW_TEMPLATES.get(template, template) for template, _ in old.drawn]
        for (_, was), (_, now) in zip(old.drawn, new.drawn, strict=True):
            assert now.keys() == was.keys()
            assert [name for name in was if was[name] != now[name]] == []
        assert new.books == old.books and new.notes == old.notes and new.heads == old.heads
        assert new.memory.written == old.memory.written
        new.answers = answers
        return new

    monkeypatch.setattr(dashboard_cache, "is_dashboard_micro_cache_enabled", lambda: True)
    listen(old_page)
    listen(page)
    listen_phone(old_page)
    listen_phone(phone_view)
    return open_it


@pytest.fixture()
def phone_shell(monkeypatch) -> tuple[str, str]:
    """휴대폰 껍데기를 켜고 휴대폰 화면의 쿠키 값을 준다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "1")
    return NARROW


@pytest.mark.parametrize("who", [DESK, CREW])
@pytest.mark.parametrize("query", QUERIES)
def test_PC_화면에_같은_값을_넘긴다(board, query, who) -> None:
    run = board(query, who=who)
    assert run.answers[0][0] == 200
    assert run.given["ship_phone"] is None and run.given["tablet_day_sheet"]
    assert len(run.memory.written) >= 2


@pytest.mark.parametrize("who", [DESK, CREW, SALES])
@pytest.mark.parametrize("query", QUERIES)
def test_휴대폰_화면에_같은_값을_넘긴다(board, phone_shell, query, who) -> None:
    given = board(query, who=who, screen=phone_shell, fragment=who is not DESK).given
    for_table = "ship_pc_table=1" in query
    assert given["ship_omit_pc_table"] is not for_table
    assert (given["ship_phone"] is None) is for_table
    assert (given["tablet_day_sheet"] is None) is not for_table


@pytest.mark.parametrize("on_phone", [False, True])
@pytest.mark.parametrize("query", [f"date={DAY}", f"date_from={TODAY}&date_to={NEXT_DAY}", f"date={FAR_DAY}", f"date={PAST_DAY}",
                                   "q=가짜", "ship_view=mine"])
def test_칸이_빈_주문도_같은_값을_넘긴다(board, phone_shell, query, on_phone) -> None:
    given = board(query, seed=_odd_ones, who=OFFICE, screen=phone_shell if on_phone else WIDE).given
    assert given["rows"] or on_phone or query == "ship_view=mine"


@pytest.mark.parametrize("query", ["", "mine=1", "ship_view=mine", "q=가짜손님&mine=1", f"ship_view=mine&date={DAY}"])
def test_배정하는_시공자의_휴대폰도_같다(board, phone_shell, query) -> None:
    assert board(query, who=INSTALLER_AT_DESK, screen=phone_shell).given["ship_phone"]


@pytest.mark.parametrize("fragment", [False, True])
@pytest.mark.parametrize("query", ["", f"date={DAY}", "q=가짜손님", "ship_view=mine", f"mine=1&date={FAR_DAY}"])
def test_화면을_아직_모르면_둘_다_싣는다(board, phone_shell, query, fragment) -> None:
    run = board(query, fragment=fragment)
    given = run.given
    assert ("<html" in run.answers[0][2]) is not fragment
    assert given["ship_phone"] and given["tablet_day_sheet"] and not given["ship_omit_pc_table"]


@pytest.mark.parametrize("query", ["", f"date={DAY}", "q=가짜손님", "ship_view=mine"])
def test_휴대폰_껍데기의_넓은_창은_PC_표를_받는다(board, phone_shell, query) -> None:
    given = board(query, screen=WIDE).given
    assert given["ship_phone"] is None and not given["ship_omit_pc_table"]


@pytest.mark.parametrize("who", [OFFICE, SALES, VIEWER, ("가짜관리", "ADMIN", None), ("가짜현장관리", "ADMIN", "CONSTRUCTION"),
                                 ("가짜생산", "STAFF", "PRODUCTION")])
@pytest.mark.parametrize("query", ["", f"date={DAY}"])
def test_팀마다_같은_권한을_넘긴다(board, query, who) -> None:
    board(query, who=who)


@pytest.mark.parametrize("on_phone", [False, True])
@pytest.mark.parametrize("query", ["", f"date={DAY}", f"date={FAR_DAY}", "q=가짜손님", "ship_view=all"])
def test_프리랜서는_제_주문만_본다(board, phone_shell, query, on_phone) -> None:
    run = board(query, who=SALES, screen=phone_shell if on_phone else WIDE,
                before=lambda user_id, ids: _hire_freelancer(user_id, [*ids[:2], ids[8], ids[11]]))
    assert run.given["shipment_freelancer_view"] and run.given["partner_request_board"] is None
    assert {row.id for row in run.given["rows"]} <= set(run.ids)
    assert len(run.given["rows"]) < 6
    assert {row.shipment_as_recommendation_link for row in run.given["rows"]} <= {None}


def test_협력사_계정은_일정판에_못_들어온다(board) -> None:
    def join(user_id: int, _ids: list[int]) -> None:
        user = db_session.get(User, user_id)
        user.role, user.partner_org_id = "PARTNER", db_session.query(PartnerOrg).one().id
        db_session.commit()

    assert board(before=join, calls=0).answers[0][0] == 302


@pytest.mark.parametrize("query", [
    f"date={DAY}", f"date={FAR_DAY}", f"date_from={PAST_DAY}&date_to={LAST_DAY}", "q=가짜손님", "mine=1"])
@pytest.mark.parametrize("who", [DESK, CREW])
def test_엑셀에_같은_줄을_싣는다(board, query, who) -> None:
    run = board(f"{query}&export=xlsx", who=who)
    assert not run.drawn and len(run.books) == 1


def test_휴대폰에서_받은_엑셀도_줄이_같다(board, phone_shell) -> None:
    assert board(f"date={DAY}&export=xlsx", screen=phone_shell).books


@pytest.mark.parametrize("query", ["", f"date={DAY}", "mine=1", "q=가짜손님", f"date_from={TODAY}&date_to={DAY}"])
def test_두_번째_요청은_담아_둔_값을_쓴다(board, query) -> None:
    run = board(query, times=2)
    names = [name for name, _seconds, _value in run.memory.written]
    assert len(names) == len(set(names)) >= 2
    assert run.drawn[0][1]["construction_panel_dates"] == run.drawn[1][1]["construction_panel_dates"]


@pytest.mark.parametrize("switch", ["true", ""])
@pytest.mark.parametrize("query", [f"date={DAY}", f"date={PAST_DAY}", f"date_from={PAST_DAY}&date_to={DAY}", "q=가짜손님"])
def test_재시공_방문도_줄에_선다(board, monkeypatch, query, switch) -> None:
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", switch)
    given = board(query, seed=_remake).given
    assert (given["remake_board"] is not None) is bool(switch)
    assert len(given["rows"]) == (0 if query == f"date={DAY}" and not switch else 1)


@pytest.mark.parametrize("query", ["", f"date={DAY}", "q=가짜손님", f"date={FAR_DAY}"])
@pytest.mark.parametrize("on_phone", [False, True])
def test_주문이_없어도_같은_화면이다(board, phone_shell, query, on_phone) -> None:
    run = board(query, seed=lambda: None, screen=phone_shell if on_phone else WIDE)
    assert run.given["rows"] == []


@pytest.mark.parametrize("hope", [DAY, FAR_DAY])
def test_희망일만_있는_주문도_날을_옮기지_않고_찾는다(board, hope) -> None:
    given = board("q=가짜손님", seed=lambda: _hoped_order(hope)).given
    assert given["selected_date"] == TODAY
    assert [bool(row.partner_request_text) for row in given["rows"]] == [True]


def test_검색은_별도_시공_주문까지_모두_찾는다(board) -> None:
    def seed() -> None:
        _hoped_order(NEXT_DAY, construction_workers=[OUTSOURCE])
        _hoped_order(LAST_DAY)

    assert len(board("q=가짜손님", seed=seed).given["rows"]) == 2


@pytest.mark.parametrize("many, day", [(303, DAY), (303, FAR_DAY)])
def test_한_화면에는_300줄까지_싣는다(board, many, day) -> None:
    def seed() -> None:
        db_session.add_all(
            Order(received_date="2026-12-01", customer_name="가짜손님", phone="010-0000-0000", address="가짜시", product="가짜장",
                  status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True, erp_stage_code="CONSTRUCTION",
                  structured_data={"items": [item(U1)], "schedule": {"construction": {"date": day}}}) for _ in range(many))
        db_session.commit()

    assert len(board(f"date={day}", seed=seed).given["rows"]) == 300


@pytest.mark.parametrize("query", [
    f"date={DAY}&foms_shell=fragment&view=x&ship_pc_table=1&export=no&extra=%26", "extra=1&extra=2&ship_view=mine"])
@pytest.mark.parametrize("who", [DESK, CREW])
def test_이어_갈_주소에는_표식을_안_옮긴다(board, phone_shell, query, who) -> None:
    given = board(query, who=who, screen=phone_shell).given
    assert given["ship_pc_table_src"].count("ship_pc_table") == given["ship_pc_table_src"].count("foms_shell") == 1
    assert "ship_pc_table" not in given["ship_xlsx_url"] and "extra=" in given["ship_xlsx_url"]


def test_바뀜_알림은_캐시에_담지_않는다(board) -> None:
    run = board(f"date={DAY}", times=2)
    assert run.given["shipment_change_banner"]["count"]
    assert not any("change" in value or "2026-12-15" in value for _name, _seconds, value in run.memory.written)


def test_확인한_바뀜은_나에게만_안_보인다(board) -> None:
    def check(user_id: int, ids: list[int]) -> None:
        db_session.add(OrderEvent(order_id=ids[0], event_type="SHIPMENT_CHANGE_ACK", payload={}, created_by_user_id=user_id,
                                  created_at=datetime.datetime(2100, 1, 1)))
        db_session.commit()

    assert not board(f"date={DAY}", before=check).given["shipment_change_banner"]["count"]


@pytest.mark.parametrize("query", ["", f"date={DAY}", "ship_view=mine"])
def test_새_껍데기를_안_쓰면_휴대폰도_PC_표를_받는다(board, monkeypatch, query) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "false")
    run = board(query, screen=NARROW)
    assert run.given["ship_phone"] is None and run.given["tablet_day_sheet"]
