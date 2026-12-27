"""포장 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 포장의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun
from tools.qa.page_steps import click

PAGE = "/erp/construction/dashboard"
#: 포장 창은 휴대폰의 현장 카드에서 연다. 한 줄을 챙겼다가 되돌리고 닫는다.
PRESSES = (click("[data-foms-packing-trigger]"), click("[data-foms-packing-check]"), click("[data-foms-packing-check]"),
           click('[data-foms-packing-sheet] [data-bs-dismiss="offcanvas"]'))


def stage_addresses(_get: Get) -> list[str]:
    """주문 번호가 드는 주소는 스테이징의 자료를 몰라 빼고 화면만 연다."""
    return [PAGE]


PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-construction-dashboard, .foms-pk-sheet, .foms-pk-prod",
    windows=".modal.show, .offcanvas.show",
    fixture="production_floor",
    tests="packing.txt",
    away="/erp/dashboard",
    api=(
        ApiRun("read", "packing_read.txt"),
        ApiRun("read-new-year", "packing_read.txt", NEW_YEAR),
        ApiRun("read-pg", "packing_read.txt", pg=True),
        ApiRun("read-phone", "packing_read.txt", phone=True),
        ApiRun("write", "packing_write.txt"),
        ApiRun("write-pg", "packing_write.txt", pg=True)),
    screens=(
        ScreenRun("phone", "packing_screens_phone.txt", ("phone",)),
        ScreenRun("sheet", "packing_screens_sheet.txt", ("tablet",)),
        ScreenRun("sheet", "packing_screens_sheet_pc.txt", ("pc",))),
    behave=(
        BehaveRun("list", "packing", ("list_*",)),
        BehaveRun("factory", "packing", ("factory_*",))),
    phone_presses=PRESSES,
    stage_addresses=stage_addresses)
