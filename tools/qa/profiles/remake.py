"""재제작 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 재제작의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun

PAGE = "/erp/construction/dashboard"


def stage_addresses(_get: Get) -> list[str]:
    """주문 번호가 드는 주소는 스테이징의 자료를 몰라 빼고 화면만 연다."""
    return [PAGE]


PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-construction-dashboard, .erp-dashboard-shipment, [data-remake-sheet]",
    new_mark="dist/remake-report.",
    windows=".modal.show, .offcanvas.show",
    fixture="production_floor",
    tests="remake.txt",
    away="/erp/dashboard",
    api=(
        ApiRun("read", "remake_read.txt"),
        ApiRun("read-new-year", "remake_read.txt", NEW_YEAR),
        ApiRun("read-pg", "remake_read.txt", pg=True),
        ApiRun("read-phone", "remake_read.txt", phone=True),
        ApiRun("write", "remake_write.txt"),
        ApiRun("write-pg", "remake_write.txt", pg=True)),
    screens=(
        ScreenRun("phone", "remake_screens_phone.txt", ("phone",)),
        ScreenRun("visit", "remake_screens_visit.txt", ("pc", "tablet"))),
    behave=(
        BehaveRun("report", "remake", ("report_*",)),
        BehaveRun("visit", "remake", ("visit_*",)),
        BehaveRun("factory", "remake", ("factory_*",))),
    stage_addresses=stage_addresses)
