"""주문 휴지통에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 휴지통의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import (
    FIRST,
    NEW_YEAR,
    ApiRun,
    AreaProfile,
    BehaveRun,
    ScreenRun,
    Shot,
)
from tools.qa.page_steps import click, fill
from tools.qa.real_orders import plan

SEARCH, EVERY = '[name="search"]', click("#select-all-trash")

PROFILE = AreaProfile(
    page="/trash",
    root=".container",
    windows=".foms-mdel-layer, .foms-mdel-toast, .modal.show, dialog[open]",
    # 옛 화면은 태그에 적고 새 화면은 묶음이 듣는, 되살릴지 묻는 말
    unseen=("onclick", "data-ask-first"),
    fixture="orders",
    tests="order_trash.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_trash_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_trash_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "order_trash_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "order_trash_write.txt"),
        ApiRun("write-pg", "order_trash_write.txt", pg=True)),
    screens=(
        ScreenRun("trash", "order_trash_screens.txt"),
        ScreenRun("delete", "order_trash_screens_phone.txt", ("phone",))),
    behave=(
        BehaveRun("restore", "order_trash", ("picking", "searching", "letter_size", "restore_refused", "restore_old",
                                                "restore_first", "restoring")),
        BehaveRun("delete", "order_trash", ("delete_window", "delete_guard", "delete_and_undo", "delete_by_sales", "delete_refused"))),
    shots=(
        FIRST,
        Shot("picked", "모두 고름", (EVERY,)),
        Shot("options", "옵션을 펼침", (click(".options-summary"),), optional=True),
        Shot("empty", "없는 말로 찾음", (fill(SEARCH, "없는말"),))),
    phone_shots=(
        FIRST,
        Shot("picked", "모두 고름", (EVERY,)),
        Shot("empty", "없는 말로 찾음", (fill(SEARCH, "없는말"),))),
    presses=(EVERY, EVERY, click('[name="selected_order"]', 1), fill(SEARCH, "없는말"), fill(SEARCH, "")),
    phone_presses=(EVERY, click('[name="selected_order"]'), fill(SEARCH, "없는말"), fill(SEARCH, "")),
    stage_addresses=plan(
        "/trash", "/trash?search=없는글", "/trash?search=장", "/trash?search=서울", "/trash?search={order}", "/trash?search={name}",
        "/trash?search={tail}", most=30))
