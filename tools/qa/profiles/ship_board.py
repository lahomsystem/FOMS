"""출고 일정판 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 일정판의 옛 코드를 지울 때 함께 지운다.

`presses` 는 스테이징의 진짜 자료에서도 누르므로 창을 열고 닫기만 한다. 저장하는 장면은 `behave/ship_board*.py` 에 있다.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from functools import cache

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go, key, narrow

PAGE = "/erp/shipment"
ESCAPE = key("Escape")
NAMES, LOAD = "[data-ship-worker-cell]", "[data-load-pick]"
RECOMMEND = "#shipment-as-recommend-btn, [data-shipment-as-recommend-open]"
CLOSE_RECOMMEND = click("#shipmentAsRecommendModal .btn-close")


def _press_day(day: date) -> Step:
    return click(f"#date-{day}, [data-ship-day='{day}']")


OTHER_DAY = _press_day(date(2026, 12, 17))
PHONE_TAB, PHONE_ROW = ".ship-ph-tab", "[data-ship-ph-row]"
# 옛 일정판이 스크립트 주소를 적어 두던 빈 칸. 남겨 두면 요소 수가 달라 나머지를 견주지 못한다
OLD_SCRIPT_LIST = ("#foms-chain-shipment-entry",)
#: 태블릿의 날짜별 남은 자수 띠. 새 화면은 막대를 svg 로 그려서, 글은 같아도 줄이 날짜마다 끊긴다.
#: 날마다 남은 자수는 왼쪽 표가 따로 보여 주므로 그쪽에서 견준다.
SPARE_STRIP = r"(?:\d+/\d+ \([월화수목금토일]\) [\d.]+/[\d.]+ ?)+"
#: 두 주에 이만큼은 있어야 바쁜 때로 본다.
ENOUGH = 50


def orders_of(get: Get, *days: date) -> list[str]:
    """그날(첫날과 끝날을 주면 그 사이) 일정판에 있는 주문 번호."""
    page = f"{PAGE}?date_from={days[0]}&date_to={days[-1]}" if len(days) > 1 else f"{PAGE}?date={days[0]}"
    return list(dict.fromkeys(re.findall(r'data-order-id="(\d+)"', get(page)[1])))


@cache
def busy_day(get: Get) -> date:
    """출고가 많은 날. 스테이징의 자료는 몇 달 전에 담은 것이라 두 주씩 거슬러 올라가며 찾는다.

    그만큼 바쁜 때가 없으면 본 것 가운데 가장 바쁜 두 주를 쓴다. 한 건도 없으면 멈춘다. 빈 화면끼리 견주면 늘 '같다'고 나온다.
    """
    most, best = 0, []
    for weeks in range(0, 60, 2):
        days = [date.today() - timedelta(weeks=weeks, days=back) for back in range(14)]
        count = len(orders_of(get, days[-1], days[0]))
        if count > most:
            most, best = count, days
        if most >= ENOUGH:
            break
    if not best:
        raise RuntimeError("출고가 있는 날을 찾지 못해 견줄 것이 없습니다")
    return max(best, key=lambda day: len(orders_of(get, day)))


def stage_addresses(get: Get) -> list[str]:
    """출고가 있는 날의 일정판과 앞뒤 날, 그날 주문의 옆 창. 목록의 주문 번호는 준비물의 것이라 스테이징에는 없다."""
    day = busy_day(get)
    near = [f"{PAGE}?date={day + timedelta(days=step)}" for step in range(-5, 8)]
    # 고른 협력사는 쿠키에 남아 뒤 화면까지 거른다. 그래서 맨 끝에 묻고 빈 값으로 지운다.
    kept = ("partner_org=1", "partner_org=all", "partner_org=")
    ways = [f"{PAGE}?date={day}&{way}" for way in ("mine=1", "ship_view=all", "ship_pc_table=1", "q=%EC%84%9C%EC%9A%B8", *kept)]
    week = f"{PAGE}?date_from={day - timedelta(days=6)}&date_to={day}"
    sheets = [f"{PAGE}/tablet-sheet/{number}" for number in orders_of(get, day)[:30]]
    return [PAGE, *near, week, *sheets, *ways]


def stage_steps(get: Get, size: str) -> list[Step]:
    """오늘은 출고가 없는 날일 수 있어, 출고가 있는 날을 먼저 연다."""
    day = busy_day(get)
    steps = [_press_day(day + timedelta(days=1)) if step == OTHER_DAY else step for step in PROFILE.presses_for(size)]
    return [go(f"{PAGE}?date={day}"), *steps]


PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-dashboard-shipment",
    windows=".modal.show, dialog[open], .foms-ship-names, .ship-as-modal, .prb-pop, .offcanvas.show",
    fixture="shipment",
    tests="ship_board.txt",
    away="/erp/construction/dashboard",
    left_behind=("#shipmentAsRecommendModal", "#scheduleMapModal"),
    without_text=(SPARE_STRIP,),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps,
    api=(
        ApiRun("read", "ship_board_read.txt"),
        ApiRun("read-pg", "ship_board_read.txt", pg=True),
        ApiRun("read-phone", "ship_board_read.txt", phone=True),
        ApiRun("read-year", "ship_board_read.txt", NEW_YEAR),
        ApiRun("write", "ship_board_write.txt"),
        ApiRun("write-pg", "ship_board_write.txt", pg=True)),
    screens=(
        ScreenRun("desk", "ship_board_screens_pc.txt", ("pc",), without=OLD_SCRIPT_LIST),
        ScreenRun("tablet", "ship_board_screens_tablet.txt", ("tablet",), without=OLD_SCRIPT_LIST),
        ScreenRun("hand", "ship_board_screens_phone.txt", ("phone",), without=OLD_SCRIPT_LIST)),
    behave=(
        BehaveRun("pc", "ship_board", ("pc_*",)),
        BehaveRun("tablet", "ship_board", ("tab_*",)),
        BehaveRun("phone", "ship_board", ("phone_*",)),
        BehaveRun("recommend", "ship_board", ("rec_*",)),
        BehaveRun("leave", "ship_board", ("leave_*",))),
    shots=(
        FIRST,
        Shot("names", "이름판", (click(NAMES),), optional=True),
        Shot("load", "상차 고르기", (ESCAPE, click(LOAD)), optional=True),
        Shot("recommend", "AS 추천", (ESCAPE, click(RECOMMEND)), optional=True)),
    phone_shots=(
        FIRST,
        Shot("all", "전체", (click(PHONE_TAB, 1),), optional=True),
        Shot("detail", "세부 창", (click(PHONE_ROW),), optional=True)),
    presses=(click(NAMES), ESCAPE, click(LOAD), ESCAPE, click(RECOMMEND), CLOSE_RECOMMEND, narrow(-240), narrow(240), OTHER_DAY),
    phone_presses=(click(PHONE_TAB, 1), click(PHONE_ROW), ESCAPE, click(PHONE_TAB)))
