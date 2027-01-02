"""생산 첫 화면과 작업 시트에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 생산 화면의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go

PAGE = "/erp/production/home"
SHEET = "/erp/production/sheet"
DAY_TAB = f"{PAGE}?day=2026-12-17"
TABS = tuple(f"{PAGE}?tab={name}" for name in ("parts", "crew", "mine", "steps", "changes", "all", "defects"))
#: 숨은 창 안에서 늘 도는 표시. 잴 때마다 돌아간 만큼이 달라 뺀다.
SPIN = (".spinner-border",)
#: 기능 스위치를 모두 끈다.
OFF = tuple(f"FOMS_{name}=0" for name in (
    "REMAKE_ENABLED", "PRODUCTION_MATERIALS", "PRODUCTION_FLOOR_ALARM", "PRODUCTION_PEN_RECORD", "PRODUCTION_LANG",
    "PRODUCTION_DEFECT_BOARD", "PRODUCTION_DEFECT_EXTRA", "PRODUCTION_DEFECT_NOTIFY", "PRODUCTION_DEFECT_TAG"))
#: 저장하지 않는 단추만 누른다.
PRESSES = (
    click('[data-foms-home-daybtn="2026-12-18"]'), go(f"{PAGE}?tab=steps"), click("[data-foms-home-steptab]", 1),
    go(f"{PAGE}?tab=all"), click('[data-foms-home-view="changed"]'), go(f"{PAGE}?tab=parts"), click("[data-pp-open]"),
    click("[data-pp-v-close]"), go(f"{SHEET}/1"), click("[data-foms-sheet-dwg-next]"))
#: 스크립트가 시작했다고 뿌리에 적는 표시. 옛것과 이름이 다르고 화면에는 드러나지 않는다.
STARTED = tuple(f"data-started-{name}" for name in (
    "as-done", "board", "days", "defect-report", "defects", "edit", "flow", "home", "pc-sheet", "pen-owners", "request",
    "request-image", "sheet", "sheet-date", "sheet-factory", "sheet-page",
    "sheet-rework", "step-confirm", "steps"))
OLD_STARTED = tuple(f"data-foms-{name}-bound" for name in (
    "as-done", "defect-report", "defects", "home", "home-days", "home-steps", "pc-sheet"))
#: 펜 스크립트의 주소를 적는 칸. 새것은 묶음 둘이다.
PEN_FILES = tuple(f"data-pp-pen-{name}" for name in ("js", "live", "erase", "white", "ink", "touch", "mag", "mag-fwd", "native", "rec"))
SHOTS = (
    FIRST, Shot("steps", "남은 공정", (go(f"{PAGE}?tab=steps"),)), Shot("parts", "도면 카드", (go(f"{PAGE}?tab=parts"),)),
    Shot("all", "찾기", (go(f"{PAGE}?tab=all"),)), Shot("defects", "불량", (go(f"{PAGE}?tab=defects"),)),
    Shot("sheet", "작업 시트", (go(f"{SHEET}/1"),)))


def stage_addresses(_get: Get) -> list[str]:
    """첫 화면의 탭만 연다. 주문 번호가 드는 주소는 스테이징의 자료를 몰라 뺀다."""
    return [PAGE, *TABS, f"{PAGE}?view=counts", "/api/production/alarms/pending"]


def stage_steps(_get: Get, _size: str) -> list[Step]:
    """저장하지 않는 단추만 누른다. 주문 번호가 드는 작업 시트는 뺀다."""
    return list(PRESSES[:-2])


PROFILE = AreaProfile(
    page=PAGE,
    root="[data-foms-prod-home], [data-foms-prod-sheet-page]",
    windows=".modal.show, [data-pp-viewer]:not([hidden]), [data-pp-modal]:not([hidden]), [data-foms-pc-sheet-box]:not([hidden])",
    fixture="production_floor",
    tests="production_floor.txt",
    new_mark="dist/production-floor-",
    away="/erp/shipment",
    unseen=(*STARTED, *OLD_STARTED, *PEN_FILES),
    api=(
        ApiRun("read", "production_floor_read.txt"),
        ApiRun("read-new-year", "production_floor_read.txt", NEW_YEAR),
        ApiRun("read-pg", "production_floor_read.txt", pg=True),
        ApiRun("read-phone", "production_floor_read.txt", phone=True),
        ApiRun("write", "production_floor_write.txt"),
        ApiRun("write-pg", "production_floor_write.txt", pg=True),
        ApiRun("off", "production_floor_off.txt", env=OFF)),
    screens=(
        ScreenRun("pages", "production_floor_screens.txt"),
        ScreenRun("press-tablet", "production_floor_screens_tablet.txt", ("tablet",), without=SPIN),
        ScreenRun("press-pc", "production_floor_screens_pc.txt", ("pc",), without=SPIN),
        ScreenRun("press-phone", "production_floor_screens_phone.txt", ("phone",), without=SPIN),
        ScreenRun("off", "production_floor_off.txt", ("pc", "tablet"), env=OFF)),
    # 보류 단추는 이 스위치를 켰을 때의 것이다. 운영도 켜 둔다.
    behave=(
        BehaveRun("board", "production_floor", env=("FOMS_ORDER_HOLD=1",)),
        BehaveRun("sheet", "production_sheet", env=("FOMS_ORDER_HOLD=1",))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=PRESSES,
    phone_presses=PRESSES,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
