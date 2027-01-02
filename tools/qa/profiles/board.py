"""현황판 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 현황판의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from urllib.parse import quote

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.behave.board_steps import UNSEEN
from tools.qa.page_steps import Step, click, key, narrow, pick

PAGE = "/erp/dashboard"
FORM = "form:has(#f-urgent)"
STAGES = ("주문접수", "실측", "도면", "고객컨펌", "생산", "시공", "AS처리")
TEAMS = ("CS", "SALES", "MEASURE", "DRAWING", "PRODUCTION", "CONSTRUCTION")
#: 화면 자료 캐시를 켠 준비물. 같은 주소의 두 번째 답은 캐시에서 나온다.
WITH_CACHE = ("QA_BOARD_CACHE=1",)
MEASURE_STAGE, DRAWING_TEAM = pick(f"{FORM} [name=stage]", 2), pick(f"{FORM} [name=team]", 4)
URGENT = click("#f-urgent")
LAST_MONTH, NEXT_MONTH = click(".foms-tower__cal-arrow", 0), click(".foms-tower__cal-arrow", 1)
A_DAY = click(".foms-tower__cal-cell[data-iso]", 15)


def stage_addresses(_get: Get) -> list[str]:
    """단계 · 팀 · 쪽 · 달력을 두루 묻는다. 찾는 말은 누구의 것도 아닌 흔한 글자다."""
    lists = [f"{PAGE}?stage={quote(stage)}" for stage in STAGES] + [f"{PAGE}?team={team}" for team in TEAMS]
    marks = [f"{PAGE}?{mark}" for mark in ("urgent=1", "has_alert=1", "mine=1", "tower_mine=1", "view=queue", "view=fragment", "page=2")]
    words = [f"{PAGE}?q={quote(word)}" for word in ("서울", "없는말없는말")]
    months = [f"{PAGE}/{part}{month}" for part in ("field-calendar", "construction-day-counts") for month in ("", "?month=2026-11", "?month=2027-01")]
    return [PAGE, *lists, *marks, *words, *months, f"{PAGE}/field-ops", f"{PAGE}/calendar-colors"]


def stage_steps(_get: Get, size: str) -> list[Step]:
    """그 크기의 화면에서 차례로 누를 것. 저장하는 단추는 누르지 않는다."""
    if size == "phone":
        return [LAST_MONTH, NEXT_MONTH, NEXT_MONTH, A_DAY]
    return [MEASURE_STAGE, DRAWING_TEAM, click(".erp-pro-pipeline__stage", 1), click(".page-link", 1)]


PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-dashboard-orders",
    windows=".foms-tablet-sheet:not([hidden]), .offcanvas.show, .modal.show, dialog[open]",
    unseen=UNSEEN,
    fixture="board",
    tests="board.txt",
    away="/erp/history/",
    api=(
        ApiRun("list", "board_list.txt"),
        ApiRun("list-new-year", "board_list.txt", NEW_YEAR),
        ApiRun("list-pg", "board_list.txt", pg=True),
        ApiRun("list-phone", "board_list.txt", phone=True),
        ApiRun("sheet", "board_sheet.txt"),
        ApiRun("sheet-pg", "board_sheet.txt", pg=True),
        ApiRun("calendar", "board_calendar.txt"),
        ApiRun("calendar-new-year", "board_calendar.txt", NEW_YEAR),
        ApiRun("calendar-pg", "board_calendar.txt", pg=True),
        ApiRun("cache", "board_cache.txt", env=WITH_CACHE),
        ApiRun("cache-phone", "board_cache.txt", phone=True, env=WITH_CACHE),
        ApiRun("cache-new-year", "board_cache.txt", NEW_YEAR, env=WITH_CACHE)),
    screens=(
        ScreenRun("desk", "board_screens_pc.txt", ("pc", "tablet")),
        ScreenRun("side", "board_screens_tablet.txt", ("tablet",)),
        ScreenRun("hand", "board_screens_phone.txt", ("phone",))),
    behave=(
        BehaveRun("lists", "board", ("filters", "pages")),
        BehaveRun("rows", "board", ("rows", "change_dates", "choose_many", "columns")),
        BehaveRun("tablet", "board", ("sheet", "sheet_read_only", "sheet_refused")),
        BehaveRun("home", "board_phone", ("calendar", "day_list", "day_refused", "colors")),
        BehaveRun("queue", "board_phone", ("home_links", "queue")),
        BehaveRun("hold", "order_hold", env=("FOMS_ORDER_HOLD=1",))),
    shots=(
        FIRST,
        Shot("stage", "실측 단계", (MEASURE_STAGE,)),
        Shot("team", "도면팀", (DRAWING_TEAM,)),
        Shot("page", "둘째 쪽", (click(".erp-pro-pipeline__stage", 0), click(".page-link", 1)), optional=True)),
    phone_shots=(
        FIRST,
        Shot("day", "그날 목록", (A_DAY,)),
        Shot("month", "다음 달", (NEXT_MONTH,), optional=True)),
    presses=(MEASURE_STAGE, URGENT, URGENT, click("#erp-grid .erp-grid-order-check"), key("Escape"), narrow(-240), narrow(240)),
    phone_presses=(LAST_MONTH, NEXT_MONTH, A_DAY, key("Escape")),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
