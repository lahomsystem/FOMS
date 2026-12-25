"""실측 현황에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, key

ROW = click(".measurement-chevron")
UNDATED = click("#btn-undated-measurement")
GLANCE = click("[data-meas-glance-row]")
CLOSE = key("Escape")

PROFILE = AreaProfile(
    page="/erp/measurement",
    root=".erp-measurement-dashboard",
    fixture="measure",
    tests="measure.txt",
    api=(
        ApiRun("read", "measure_read.txt"),
        ApiRun("read-new-year", "measure_read.txt", NEW_YEAR),
        ApiRun("read-pg", "measure_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "measure_read.txt", phone=True),
        ApiRun("write", "measure_write.txt"),
        ApiRun("write-pg", "measure_write.txt", pg=True)),
    screens=(ScreenRun("main", "measure_screens.txt", without=("#foms-chain-measurement-entry",)),),
    behave=(
        BehaveRun("look", "measure", ("rows", "search", "undated", "glance", "sheet", "tablet_list", "leave_and_return")),
        BehaveRun("save", "measure", ("managers", "visits", "deliveries"))),
    shots=(
        FIRST,
        Shot("row", "주문 하나를 펼침", (ROW,), optional=True),
        Shot("undated", "날짜 없는 실측 창", (UNDATED,), optional=True)),
    phone_shots=(
        FIRST,
        Shot("sheet", "한눈 목록에서 주문 창", (GLANCE,), optional=True)),
    presses=(ROW, click(".measurement-chevron", 1), ROW, UNDATED, CLOSE, click("td.manager-cell"), CLOSE),
    phone_presses=(click("[data-meas-glance-tab]", 1), click("[data-meas-glance-tab]"), GLANCE, click("[data-meas-sheet-step]", 1)))
