"""과거 이력 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 이력의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from urllib.parse import quote

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, fill, key, narrow, pick

PAGE = "/erp/history/"
FORM = ".erp-pro-filters-form"
STAGES = ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED", "AS")
SEARCH, SUBMIT = f"{FORM} [name=q]", click(f"{FORM} [type=submit]")
OPEN_ROW = click(".history-chevron")
#: 단계 펼침 목록에서 '완료'의 차례.
COMPLETED = 7
CHIPS = ".erp-history-stage-chips a"


def stage_addresses(_get: Get) -> list[str]:
    """단계 · 쪽 · 찾는 말 · 내 것만을 두루 묻는다. 찾는 말은 누구의 것도 아닌 흔한 글자다."""
    lists = [f"{PAGE}?stage={stage}" for stage in STAGES]
    pages = [f"{PAGE}?stage=COMPLETED&page={page}" for page in (2, 3, 9999)]
    words = [f"{PAGE}?q={quote(word)}&from_search=1" for word in ("서울", "ㄱ", "#1", "없는말없는말")]
    return [PAGE, *lists, *pages, *words, f"{PAGE}?mine=1", f"{PAGE}?mine=1&stage=COMPLETED",
            f"{PAGE}?date_from=2026-01-01&date_to=2026-01-31", f"{PAGE}?view=fragment&stage=COMPLETED"]


def stage_steps(_get: Get, size: str) -> list[Step]:
    """그 크기의 화면에서 차례로 누를 것."""
    if size == "phone":
        return [click(CHIPS, 8), click(CHIPS, 3), click(CHIPS, 0)]
    return [pick(f"{FORM} [name=stage]", COMPLETED), SUBMIT, OPEN_ROW, OPEN_ROW, click(".page-link", 1), OPEN_ROW,
            fill(SEARCH, "서울"), SUBMIT, OPEN_ROW]


PROFILE = AreaProfile(
    page=PAGE,
    root=".erp-history-mobile-shell",
    windows=".offcanvas.show, .modal.show, dialog[open]",
    # 줄 이름과 옆 창 주소는 새 화면에서 바뀌거나 없어졌다. 보이는 모양으로 견준다.
    # data-graft-done 은 공용 스크립트가 서버 답을 받은 뒤에 붙인다. 언제 붙는지는 이 화면과 상관없다.
    unseen=("class", "style", "hidden", "aria-hidden", "data-foms-sheet-url", "data-graft-done"),
    fixture="board",
    tests="history.txt",
    away="/erp/drawing-workbench",
    api=(
        ApiRun("read", "history_read.txt"),
        ApiRun("read-new-year", "history_read.txt", NEW_YEAR),
        ApiRun("read-pg", "history_read.txt", pg=True),
        ApiRun("bad-dates-pg", "history_bad_dates.txt", pg=True),
        ApiRun("read-phone", "history_read.txt", phone=True)),
    screens=(
        ScreenRun("desk", "history_screens_pc.txt", ("pc", "tablet")),
        ScreenRun("rows", "history_screens_rows.txt", ("pc",)),
        ScreenRun("hand", "history_screens_phone.txt", ("phone",))),
    behave=(
        BehaveRun("pc", "history", ("pc_filters", "pc_rows", "pc_pages", "pc_shell")),
        BehaveRun("tablet", "history", ("tablet_list",)),
        BehaveRun("phone", "history", ("phone_lists", "phone_pages"))),
    shots=(
        FIRST,
        Shot("list", "끝난 주문", (pick(f"{FORM} [name=stage]", COMPLETED), SUBMIT)),
        # 태블릿 목록에는 펴는 화살표가 없다.
        Shot("open", "줄을 폄", (OPEN_ROW,), optional=True),
        Shot("page", "둘째 쪽", (click(".page-link", 1),))),
    phone_shots=(FIRST, Shot("list", "단계를 고름", (click(CHIPS, 8),))),
    presses=(pick(f"{FORM} [name=stage]", COMPLETED), SUBMIT, OPEN_ROW, OPEN_ROW, key("Escape"), click(".page-link", 1),
             click('[data-foms-fs-step="1"]'), narrow(-240), narrow(240)),
    phone_presses=(click(CHIPS, 8), click(CHIPS, 0)),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
