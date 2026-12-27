"""주문 목록에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 목록의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import (
    FIRST,
    NEW_YEAR,
    ApiRun,
    AreaProfile,
    BehaveRun,
    Get,
    ScreenRun,
    Shot,
)
from tools.qa.page_steps import Step, click, fill, narrow, pick

SEARCH = "#order-search-input"
OPTIONS, NOTES, EVERY = (click(spot) for spot in ("#toggle-all-options", "#toggle-all-notes", "#select-all"))


def stage_steps(get: Get, size: str) -> list[Step]:
    """그 크기의 화면에서 누를 것. 태블릿과 휴대폰에서는 주문 현황으로 넘어가 누를 것이 없다."""
    return list(PROFILE.presses) if size == "pc" else []


PROFILE = AreaProfile(
    page="/",
    root=".order-list-container",
    fixture="orders",
    tests="order_list.txt",
    # 옛 화면은 태그에 적고 새 화면은 묶음이 듣는, 지울지 묻는 말
    unseen=("onclick", "data-list-confirm"),
    away="/erp/completion",
    api=(
        ApiRun("read", "order_list_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_list_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "order_list_phone.txt", NEW_YEAR, phone=True),
        ApiRun("write", "order_list_write.txt"),
        ApiRun("write-pg", "order_list_write.txt", pg=True)),
    screens=(ScreenRun("list", "order_list_screens.txt", ("pc",)),),
    behave=(
        BehaveRun("look", "order_list", ("picking", "opening", "searching", "column_filters", "column_width", "narrow_window", "letter_size")),
        BehaveRun("save", "order_list", ("nothing_to_do", "bulk", "one_line", "refused"))),
    shots=(
        FIRST,
        Shot("options", "옵션을 모두 펼침", (fill(SEARCH, "options"), OPTIONS)),
        Shot("notes", "비고를 모두 펼침", (NOTES,)),
        Shot("picked", "모두 고름", (EVERY,)),
        Shot("empty", "없는 말로 찾음", (fill(SEARCH, "없는말"),))),
    presses=(
        OPTIONS, NOTES, OPTIONS, EVERY, click('[name="selected_order"]', 1), pick("#bulk-action", 2), click("tr[data-order-id] .th-id", 2),
        fill(SEARCH, "없는말"), fill(SEARCH, ""), pick('[name="filter_status"]', 2), click("#apply-column-filters-btn"),
        click('[title="컬럼 필터 초기화"]'), narrow(-240), narrow(240)),
    stage_steps=stage_steps)
