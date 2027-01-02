"""PC 와 태블릿의 출고 표 · 시공 목록 · 시공 작업 화면에 적는 분할시공 표시.

시험마다 옛 코드와 새 코드로 한 번씩 돈다.
음성 대조: 시공일이 하루인 주문, AS 로 가는 줄, 제품과 이어지지 않은 도면.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
import time_machine

import foms.services.split_install.rounds as rounds_module
from db import db_session
from foms.services.orders.schedule_row_kind import ROW_IS_AS_ATTR
from foms.services.split_install.rows import attach_row_split
from models import OrderScheduleDate
from tests.areas.split_install.scene import BAR, FIRST, FRIDGE, HANGER, POWDER, SECOND, order_of, split_order
from tests.support.dashboard_cache_reset import reset_dashboard_cache  # noqa: F401 (저절로 도는 준비)
from tests.support.drawing_fix_transfer_seed import login, make_user
from tests.support.production_factory_seed import set_cookies
from tools.qa.fixtures import construction as fixture

NEW_AREAS = "ship_board,ship_assign,production_base,construction_home"
MOUSE = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"}
ANDROID = {"User-Agent": "Mozilla/5.0 (Linux; Android 14; iPlay70) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"}
SHIPMENT = {"construction_workers": ["홍기사"]}
CLOSED = {"stage": "CONSTRUCTION", "history": [
    {"stage": "CONSTRUCTION", "updated_at": f"{FIRST}T01:00:00", "note": "시공 시작"},
    {"stage": "CONSTRUCTION", "updated_at": f"{FIRST}T08:00:00", "note": "부분 시공 끝 (홈바장 · 파우더장) — 남은 시공 1/6"}]}
SENT = [{"action": "TRANSFER", "transferred_at": "2026-12-20 10:00:00"}]
Open = Callable[..., str]


@pytest.fixture(autouse=True, params=["", NEW_AREAS], ids=["old", "new"])
def side(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """옛 코드나 새 코드로 가게 하고, 오늘을 2차 시공일로 둔다."""
    for name, value in fixture.ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("FOMS_NEW_AREAS", request.param)
    monkeypatch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
    with time_machine.travel(f"{SECOND}T14:00:00+09:00", tick=False):
        yield


@pytest.fixture
def pc(client: Any) -> Open:
    user = make_user("정관리", team="CS", role="ADMIN")

    def read(url: str) -> str:
        login(client, user)
        set_cookies(client, MOUSE)
        res = client.get(url)
        assert res.status_code == 200, url
        return str(res.get_data(as_text=True))
    return read


@pytest.fixture
def tablet(client: Any, monkeypatch: pytest.MonkeyPatch) -> Open:
    user = make_user("정관리", team="CS", role="ADMIN")
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))

    def read(url: str) -> str:
        login(client, user)
        set_cookies(client, TABLET)
        res = client.get(url, headers=ANDROID)
        assert res.status_code == 200, url
        return str(res.get_data(as_text=True))
    return read


def _seed(*days: str, stage: str = "CONSTRUCTION", **more: Any) -> int:
    """분할시공 주문. 시공일 줄까지 넣는다."""
    oid = split_order(stage, **{"shipment": SHIPMENT, **more})
    db_session.query(OrderScheduleDate).filter_by(order_id=oid).delete()
    db_session.add_all([OrderScheduleDate(order_id=oid, kind="construction", date=day, source="beta_schedule") for day in days or (FIRST, SECOND)])
    db_session.commit()
    return oid


def _after_first(**more: Any) -> int:
    return _seed(**{"done": (BAR, POWDER), "workflow": CLOSED, "drawing_transfer_history": SENT, **more})


def _ship(day: str = SECOND) -> str:
    return f"/erp/shipment?date={day}&mine=0"


def _cons(query: str) -> str:
    return f"/erp/construction/dashboard?{query}"


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _one(pattern: str, html: str) -> str:
    found = re.search(pattern, html, re.S)
    assert found, pattern
    return found.group(0)


def _pc_cell(html: str, oid: int) -> str:
    return _one(r'<td class="cell-wrap shipment-product-cell".*?</td>', html[html.index(f'id="shipment-row-{oid}"'):])


def _tablet_cell(html: str, oid: int) -> str:
    return _one(r'<td class="foms-tablet-shipgrid__product">.*?</td>', html[html.index(f'id="shipment-tgrid-row-{oid}"'):])


def _list_row(html: str, oid: int) -> str:
    return _one(rf'<tr class="erp-main-row" data-order-id="{oid}".*?</tr>', html)


def _cell(row: str, label: str) -> str:
    return _plain(_one(rf'<td data-label="{label}".*?</td>', row))


def _tablet_row(html: str, oid: int) -> str:
    return _plain(_one(rf'<a class="foms-cons-row[^>]*data-order-id="{oid}".*?</a>', html))


def _panel(html: str, oid: int) -> str:
    return html[html.index(f'data-cwork-panel="{oid}"'):html.index(f'data-cwork-confirm="{oid}"')]


def _chips(html: str) -> list[str]:
    return [_plain(text) for text in re.findall(r'<button[^>]*foms-cwork-sheet-chip.*?</button>', html, re.S)]


# 출고 표
@pytest.mark.parametrize(("device", "cell"), [("pc", _pc_cell), ("tablet", _tablet_cell)])
def test_the_shipping_table_names_the_round_and_the_other_day(request: pytest.FixtureRequest, device: str, cell: Callable[[str, int], str]) -> None:
    read, oid = request.getfixturevalue(device), _after_first()
    html = read(_ship())
    assert _plain(cell(html, oid)) == "분할 2차 냉장고장 1차 12/28 시공 끝" and html.count("dist/split-install.css") == 1
    assert _plain(cell(read(_ship(FIRST)), oid)).startswith("분할 1차 홈바장") and "2차 1/6 냉장고장 남음" in cell(read(_ship(FIRST)), oid)


def test_the_saved_picture_reads_only_the_items(pc: Open) -> None:
    """[이미지 저장]은 제품 줄만 읽는다. 배지와 다른 차수 글이 제품 이름에 섞이면 안 된다."""
    oid = _after_first()
    cell = _pc_cell(pc(_ship()), oid)
    assert re.findall(r'<div class="shipment-product-line"[^>]*>(.*?)</div>', cell, re.S) == ["냉장고장"]


def test_an_outside_item_does_not_leave_the_first_round_unfinished(pc: Open, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rounds_module, "outsource_of", lambda _order: frozenset({HANGER}))
    oid = _after_first(hanger=True)
    assert "1차 12/28 시공 끝" in _pc_cell(pc(_ship()), oid)
    row = _list_row(pc(_cons("")), oid)
    assert _cell(row, "단계") == "시공대기 분할 2차" and _cell(row, "시공일") == "2026-12-28 끝 2027-01-06"
    assert "시스템행거 (외주) 완료 확인 전" in _cell(row, "제품")


def test_an_item_nobody_closed_is_named(pc: Open) -> None:
    oid = _after_first(hanger=True)
    assert "1차 12/28 시스템행거 완료 확인 전" in _pc_cell(pc(_ship()), oid)


# PC 시공 목록
def test_the_construction_list_splits_items_and_days(pc: Open) -> None:
    oid = _after_first()
    html = pc(_cons(""))
    row = _list_row(html, oid)
    assert _cell(row, "단계") == "시공대기 분할 2차"
    assert _cell(row, "제품") == "1차 12/28 홈바장 · 파우더장 시공 끝 2차 1/6 냉장고장 이번 시공"
    assert _cell(row, "시공일") == "2026-12-28 끝 2027-01-06"
    assert html.count("dist/split-install.css") == 1


def test_an_order_still_in_production_keeps_saying_so(pc: Open) -> None:
    oid = _seed(stage="PRODUCTION")
    assert _cell(_list_row(pc(_cons("")), oid), "단계") == "생산 · 부분 시공 분할 2차"


@pytest.mark.parametrize(("today", "stage", "items"), [
    ("2026-12-27", "시공대기 분할 1차", "1차 12/28 홈바장 시공 끝 1차 12/28 파우더장 이번 시공 2차 1/6 냉장고장 시공 전"),
    (FIRST, "시공대기 분할 1차", "1차 12/28 홈바장 시공 끝 1차 12/28 파우더장 이번 시공 2차 1/6 냉장고장 시공 전"),
    ("2027-01-02", "시공대기 분할 2차", "1차 12/28 홈바장 시공 끝 1차 12/28 파우더장 완료 확인 전 2차 1/6 냉장고장 이번 시공"),
    (SECOND, "시공대기 분할 2차", "1차 12/28 홈바장 시공 끝 1차 12/28 파우더장 완료 확인 전 2차 1/6 냉장고장 이번 시공"),
])
def test_an_unmarked_item_does_not_hold_the_list_back(pc: Open, today: str, stage: str, items: str) -> None:
    """끝 표시가 빠진 제품이 남아 있어도 1차 시공일이 지나면 2차가 이번 시공이다."""
    oid = _after_first(done=(BAR,))
    with time_machine.travel(f"{today}T14:00:00+09:00", tick=False):
        row = _list_row(pc(_cons("")), oid)
    assert (_cell(row, "단계"), _cell(row, "제품")) == (stage, items)


def test_the_last_round_done_first_still_names_what_is_left(pc: Open) -> None:
    oid = _after_first(done=(BAR, FRIDGE))
    row = _list_row(pc(_cons("")), oid)
    assert _cell(row, "단계") == "2차 시공 끝 분할 2차"
    assert "1차 12/28 파우더장 완료 확인 전" in _cell(row, "제품")


def test_an_item_built_over_two_days_belongs_to_todays_round(pc: Open) -> None:
    oid = _after_first(done=(BAR,), days={FRIDGE: SECOND, POWDER: f"{FIRST}, {SECOND}"})
    assert "2차 1/6 냉장고장 · 파우더장 이번 시공" in _cell(_list_row(pc(_cons("")), oid), "제품")


def test_an_item_finished_before_its_last_day_does_not_hold_the_list_back(pc: Open) -> None:
    oid = _after_first(days={FRIDGE: SECOND, POWDER: f"{FIRST}, 2026-12-29"})
    with time_machine.travel(f"{FIRST}T19:00:00+09:00", tick=False):
        assert _cell(_list_row(pc(_cons("")), oid), "단계") == "시공대기 분할 2차"


# 태블릿 시공
def test_the_tablet_list_shows_this_round(tablet: Open) -> None:
    oid = _after_first()
    row = _tablet_row(tablet(_cons(f"date={SECOND}")), oid)
    assert "분할 2차 냉장고장 1차 12/28 시공 끝" in row and "이번 도면 1장" in row
    assert "이번 도면 2장" in _tablet_row(tablet(_cons(f"date={FIRST}")), oid)


def test_the_work_screen_opens_with_this_rounds_drawing(tablet: Open) -> None:
    oid = _after_first()
    html = tablet(_cons(f"date={SECOND}&focus_order={oid}"))
    card = _plain(_one(rf'<button type="button" class="foms-cwork-card[^>]*data-order-id="{oid}".*?</button>', html))
    assert card.startswith("시공대기 분할 2차") and card.endswith("냉장고장")
    panel = _panel(html, oid)
    assert "· 냉장고장" in _plain(panel)
    chips = _chips(panel)
    assert len(chips) == 3 and [chip.endswith("시공 끝") for chip in chips] == [False, True, True]
    assert f'id="cwork-rest-{oid}" hidden' in panel and "1차 도면 2장 보기" in panel
    assert "이번 도면 1장 · 12/20" in panel


def test_the_finished_day_says_the_round_is_over(tablet: Open) -> None:
    oid = _after_first()
    html = tablet(_cons(f"date={FIRST}&focus_order={oid}"))
    card = _plain(_one(rf'<button type="button" class="foms-cwork-card[^>]*data-order-id="{oid}".*?</button>', html))
    assert card.startswith("1차 시공 끝 분할 1차") and "1차 12/28 홈바장 · 파우더장 시공 끝" in _plain(_panel(html, oid))


# 음성 대조
def test_drawings_without_an_item_are_never_folded(tablet: Open) -> None:
    oid = _after_first(linked=False)
    panel = _panel(tablet(_cons(f"date={SECOND}&focus_order={oid}")), oid)
    assert len(_chips(panel)) == 3 and "spl-more" not in panel and "이번 도면 3장" in panel


def test_an_order_done_in_one_day_looks_as_before(pc: Open, tablet: Open) -> None:
    oid = _seed(SECOND, days={}, schedule={"construction": {"date": SECOND}}, drawing_transfer_history=SENT)
    for html in (pc(_ship()), pc(_cons("")), tablet(_ship()), tablet(_cons(f"date={SECOND}")), tablet(_cons(f"date={SECOND}&focus_order={oid}"))):
        assert str(oid) in html and "spl-" not in html and "split-install" not in html
    assert _cell(_list_row(pc(_cons("")), oid), "시공일") == SECOND
    assert "최종 도면 3장" in _tablet_row(tablet(_cons(f"date={SECOND}")), oid)


def test_a_row_for_an_as_visit_says_nothing_about_rounds(client: Any) -> None:
    order = order_of(_after_first())
    attach_row_split([order])
    assert order.shipment_split is not None
    setattr(order, ROW_IS_AS_ATTR, True)
    attach_row_split([order])
    assert order.shipment_split is None
