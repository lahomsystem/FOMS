"""생산 자재 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 생산 자재의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go

PAGE = "/erp/production/materials"
STATS = f"{PAGE}/stats"
HOME = "/erp/production/home"
API = "/api/production/materials"
#: 준비물에서 자재를 적은 주문. 적은 도면 · 자재 없음 · 아직 안 적은 도면이 하나씩 있다.
FILLED_ORDER, FILLED_DAY = 9, "2026-12-19"
OPEN_SHEET = (go(f"{HOME}?day={FILLED_DAY}"), click(f'[data-foms-mat="{FILLED_ORDER}"]'))
FILTERS = tuple(click("#fpmCatFilter button", nth) for nth in (1, 2, 0))
PERIODS = tuple(click(f'[data-fms-period="{name}"]') for name in ("week", "last", "custom", "month"))
FACTORIES = tuple(click(f'[data-fms-factory="{number}"]') for number in (1, 2, 0))
PRESSES = (*FILTERS, go(STATS), *PERIODS, *FACTORIES)
SHOTS = (FIRST, Shot("stats", "자재 통계", (go(STATS),)))


def stage_addresses(_get: Get) -> list[str]:
    """자재 목록 · 직접 적은 이름 · 통계를 묻는다. 주문 번호가 드는 주소는 스테이징의 자료를 몰라 뺀다."""
    stats = f"{API}/stats"
    return [PAGE, STATS, API, f"{API}/free-names", stats, *(f"{stats}?factory={number}" for number in (1, 2))]


def stage_steps(_get: Get, _size: str) -> list[Step]:
    """저장하지 않는 단추만 누른다."""
    return list(PRESSES)


PROFILE = AreaProfile(
    page=PAGE,
    root="[data-fpm-admin], [data-fms-page]",
    windows="[data-foms-mat-modal]:not([hidden])",
    fixture="production_floor",
    tests="production_materials.txt",
    new_mark="dist/production-materials.js",
    away=HOME,
    api=(
        ApiRun("read", "production_materials_read.txt"),
        ApiRun("read-new-year", "production_materials_read.txt", NEW_YEAR),
        ApiRun("read-pg", "production_materials_read.txt", pg=True),
        ApiRun("read-phone", "production_materials_read.txt", phone=True),
        ApiRun("write", "production_materials_write.txt"),
        ApiRun("write-pg", "production_materials_write.txt", pg=True),
        ApiRun("off", "production_materials_off.txt", env=("FOMS_PRODUCTION_MATERIALS=0",))),
    screens=(
        ScreenRun("pages", "production_materials_screens.txt"),
        ScreenRun("home", "production_materials_screens_home.txt", ("pc", "tablet")),
        ScreenRun("sheet", "production_materials_screens_sheet.txt", ("tablet",))),
    behave=(
        BehaveRun("sheet", "production_materials", ("sheet_*",)),
        BehaveRun("pages", "production_materials", ("admin_*", "stats_*"))),
    shots=(*SHOTS, Shot("sheet", "도면별 자재 입력 창", OPEN_SHEET)),
    phone_shots=SHOTS,
    presses=(*PRESSES, *OPEN_SHEET, click("[data-mat-close]")),
    phone_presses=PRESSES,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
