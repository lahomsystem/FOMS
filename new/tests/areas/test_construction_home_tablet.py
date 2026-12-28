"""태블릿 첫 화면 · 하루 상세 · 날짜 없는 집이 옛 코드와 새 코드에서 똑같은지 나란히 불러 견준다."""
from __future__ import annotations

import datetime as dt
from itertools import product

import pytest

from db import db_session
from foms.areas.construction_home.queries import tablet_days as new_days
from foms.areas.construction_home.service import tablet_first as new_first
from foms.areas.construction_home.service import tablet_view as new_view
from foms.services.construction import tablet_first as old_first
from foms.services.construction import tablet_view as old_view
from foms.services.orders.schedule_row_kind import ROW_DAY_ATTR, ROW_IS_AS_ATTR
from models import Order
from tests.support.construction_home_seed import DAYS, TODAY, VIEWERS, Seeded, same, seeded
from tools.qa.fixtures.construction import HELPER, INSTALLER

__all__ = ["seeded"]

#: 시공자 칸: 주소에 없음 · 전체 · 시공자 · 계정이 없는 시공자 · 없는 이름.
_WORKERS = (None, "", INSTALLER, HELPER, "홍길동")
_ROW_MARKS = (ROW_IS_AS_ATTR, ROW_DAY_ATTR, old_view.ROW_IS_WISH_ATTR, old_view.ROW_WISH_TIME_ATTR)


def _plain(view: dict) -> dict:
    """주문을 번호와 줄 표시로 바꾼 상세 값. 주문은 부를 때마다 새로 읽어 그대로는 견줄 수 없다."""
    orders = [(order.id, *(getattr(order, mark, None) for mark in _ROW_MARKS)) for order in view["orders"]]
    return {**view, "orders": orders}


def test_first_screen_is_the_same(seeded: Seeded) -> None:
    """누가 어느 날을 열어도 날짜 띠 · 묶음 · 시공자 칸 · 색 · 쿼리 수가 같다."""
    filled = 0
    for (who, mine), day in product(VIEWERS, DAYS):
        found = same(*(lambda build=module.build_tablet_first: build(
            db_session, user=seeded.user(who), mine_only=mine, selected=day, today=TODAY,
        ) for module in (old_first, new_first)), case=(who, mine, day))
        filled += bool(found["sections"])
    assert filled > 20


def test_first_screen_choices_are_the_same(seeded: Seeded) -> None:
    """시공자 칸 · 협력사 칸 · 프리랜서 · 넘겨받은 시공자 명단을 어떻게 골라도 같다."""
    crew = [{"name": HELPER, "capacity": 1, "off_dates": []}]
    partner = str(seeded.user("partner").partner_org_id)
    chosen = set()
    for worker, org, free, settings in product(_WORKERS, ("", partner), (False, True), (None, crew, [])):
        found = same(*(lambda build=module.build_tablet_first: build(
            db_session, user=seeded.user("installer"), mine_only=False, partner_org=org, selected=None, worker=worker,
            worker_settings=settings, is_freelancer=free, today=TODAY,
        ) for module in (old_first, new_first)), case=(worker, org, free, settings))
        chosen.add(found["worker"])
    assert chosen == {"", INSTALLER, HELPER, "홍길동"}


def test_first_screen_at_the_cap_is_the_same(seeded: Seeded, monkeypatch: pytest.MonkeyPatch) -> None:
    """그날 줄이 상한에 닿아도 집 수와 숨긴 수가 같다."""
    for module in (old_first, new_first, new_days):
        monkeypatch.setattr(module, "DAY_ROWS_CAP", 5)
    hidden = 0
    for who, mine in VIEWERS:
        found = same(*(lambda build=module.build_tablet_first: build(
            db_session, user=seeded.user(who), mine_only=mine, today=TODAY) for module in (old_first, new_first)),
            case=(who, mine))
        hidden += sum(section["hidden"] for section in found["sections"])
    assert hidden > 0


@pytest.mark.parametrize("base", [dt.date(2026, 12, 16), dt.date(2026, 12, 24), dt.date(2027, 1, 1)])
def test_strip_across_the_year_is_the_same(seeded: Seeded, base: dt.date) -> None:
    """띠가 해를 넘어가도 공휴일 · 주말 · 오늘 표시가 같다."""
    for day in ("2025-12-25", "2026-12-25", "2027-01-01", "2028-01-01"):
        found = same(*(lambda build=module.build_tablet_first: build(
            db_session, user=None, mine_only=False, selected=day, today=base) for module in (old_first, new_first)),
            case=(base, day))
        assert found["selected_meta"]["is_holiday"] is True


def test_day_groups_are_the_same(seeded: Seeded) -> None:
    """그날 줄을 바로 묶어도 칸 값과 숨긴 집 수가 같다."""
    days = [day for day in DAYS if day and day != "모름"]
    for day, preview in product(days, (False, True)):
        same(*(lambda first=first, fetch=fetch: first.build_day_section(
            day, fetch(db_session, [], [day]), [{"name": INSTALLER}], count=99, preview=preview,
        ) for first, fetch in ((old_first, old_first.fetch_day_orders), (new_first, new_days.fetch_day_orders))), case=day)


def test_detail_list_is_the_same(seeded: Seeded) -> None:
    """어느 집을 어느 날로 열어도 왼쪽 목록의 차례 · 줄 표시 · 쿼리 수가 같다."""
    ids = [seeded.order(name).id for name in (
        "시공손님오전", "시공손님날짜없음", "나눔손님둘째날", "다시손님방문", "에이손님담당", "협력손님희망오늘")]
    for (who, mine), day, focus in product(VIEWERS[:5], ("2026-12-16", "2026-12-17", "2026-12-27", None), ids):
        same(*(lambda view=module: _plain(view.build_detail(
            db_session, focus=db_session.get(Order, focus), user=seeded.user(who), mine_only=mine,
            partner_org="", date_arg=day, worker_arg=None, today=TODAY,
        )) for module in (old_view, new_view)), case=(who, mine, day, focus))


def test_undated_list_is_the_same(seeded: Seeded, monkeypatch: pytest.MonkeyPatch) -> None:
    """날짜 없는 집의 수 · 차례 · '더 있음' 표시가 같다."""
    for cap in (200, 1):
        monkeypatch.setattr(old_view, "DAY_ROWS_CAP", cap)
        monkeypatch.setattr(new_view, "DAY_ROWS_CAP", cap)
        for (who, mine), worker in product(VIEWERS, (None, INSTALLER, HELPER)):
            found = same(*(lambda view=module: _plain(view.build_undated(
                db_session, user=seeded.user(who), mine_only=mine, partner_org="", date_arg="모름", worker_arg=worker,
            )) for module in (old_view, new_view)), case=(cap, who, mine, worker))
            assert found["count"] <= cap


def test_day_to_open_is_the_same(seeded: Seeded) -> None:
    """날짜 없이 연 집의 날과, 그날 줄이 시공인지 AS 방문인지가 모든 집에서 같다."""
    picked, kinds = set(), set()
    for number in [order.id for order in seeded.orders()]:
        for today, is_as, as_status in product((TODAY, dt.date(2026, 12, 9), dt.date(2028, 1, 1), None), (False, True), (False, True)):
            picked.add(same(*(lambda view=module: view.resolve_focus_day(
                db_session, number, today, is_as=is_as, as_status=as_status) for module in (old_view, new_view)),
                case=(number, today, is_as, as_status)))
        for day in ("", *(day for day in DAYS if day)):
            kinds.add(same(*(lambda view=module: view.day_row_kinds(db_session, number, day)
                             for module in (old_view, new_view)), case=(number, day)))
    assert None in picked and len(picked) > 8
    assert kinds >= {None, (True, False), (False, True)}


def test_remake_day_follows_the_switch(seeded: Seeded, monkeypatch: pytest.MonkeyPatch) -> None:
    """재시공 재방문 날은 재시공 기능을 켰을 때만 시공 줄로 센다."""
    number = seeded.order("다시손님방문").id
    for switch, want in (("1", (True, False)), ("0", None)):
        monkeypatch.setenv("FOMS_REMAKE_ENABLED", switch)
        assert same(*(lambda view=module: view.day_row_kinds(db_session, number, TODAY.isoformat())
                      for module in (old_view, new_view)), case=switch) == want
