"""지방 · 자가실측 주문판에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click

OTHERS = click("button:has(#toggle-text)")
JUMP = click("#regional-jumpbar a", 2)
CARD = click("table.regional-mcards > tbody > tr")

PROFILE = AreaProfile(
    page="/regional_dashboard",
    root=".regional-dashboard, .self-measurement-dashboard",
    fixture="regional",
    tests="regional.txt",
    api=(
        ApiRun("read", "regional_read.txt"),
        ApiRun("read-new-year", "regional_read.txt", NEW_YEAR),
        ApiRun("read-pg", "regional_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "regional_read.txt", phone=True),
        ApiRun("write", "regional_write.txt"),
        ApiRun("write-pg", "regional_write.txt", pg=True)),
    screens=(ScreenRun("main", "regional_screens.txt"),),
    behave=(
        BehaveRun("look", "regional", ("filters", "jumps", "search", "drawings", "share", "phone_cards")),
        BehaveRun("save", "regional", ("checks", "dates", "memos", "self_board", "refused"))),
    shots=(
        FIRST,
        Shot("others", "완료된 주문도 봄", (OTHERS,)),
        Shot("jump", "아래 묶음으로 감", (JUMP,), optional=True)),
    phone_shots=(
        FIRST,
        Shot("card", "주문 카드를 펼침", (CARD,))),
    presses=(OTHERS, OTHERS, click(".memo-toggle-btn"), click(".memo-toggle-btn")),
    phone_presses=(CARD, JUMP, CARD))
