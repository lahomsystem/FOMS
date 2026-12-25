"""포장 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 포장의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun

PAGE = "/erp/shipment"


def stage_addresses(_get: Get) -> list[str]:
    """주문 번호가 드는 주소는 스테이징의 자료를 몰라 빼고 화면만 연다."""
    return [PAGE]


PROFILE = AreaProfile(
    page=PAGE,
    root=".foms-pk-sheet, .foms-pk-prod",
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
    stage_addresses=stage_addresses)
