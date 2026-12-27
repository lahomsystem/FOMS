"""AI 제안함에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. AI 제안함의 옛 코드를 지울 때 함께 지운다.

이 덩이는 제 화면이 없고 제안 표시가 실린 주문 현황에서 돈다.
"""
from __future__ import annotations

from tools.qa.area_profiles import (
    FIRST,
    NEW_YEAR,
    ApiRun,
    AreaProfile,
    BehaveRun,
    ScreenRun,
)
from tools.qa.page_steps import click

#: 실제 자료에 제안이 하나도 없으면 누를 칩이 없다.
CHIP = "[data-graft-slot]:not([hidden])"

PROFILE = AreaProfile(
    page="/erp/dashboard",
    root=".erp-dashboard-orders",
    fixture="orders",
    tests="order_inbox.txt",
    new_mark=None,
    away="/erp/completion",
    api=(
        ApiRun("read", "order_inbox_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_inbox_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_inbox_write.txt"),
        ApiRun("write-pg", "order_inbox_write.txt", pg=True),
        ApiRun("decide", "order_inbox_decide.txt"),
        ApiRun("decide-pg", "order_inbox_decide.txt", pg=True)),
    screens=(ScreenRun("queue", "order_inbox_screens.txt"),),
    behave=(
        BehaveRun("look", "order_inbox", ("chips", "marks", "not_shown", "no_answer", "box_open_close")),
        BehaveRun("decide", "order_inbox", ("decide_refused", "changed_since", "approving", "refusing"))),
    shots=(FIRST,),
    phone_shots=(FIRST,),
    presses=(click(CHIP),),
    phone_presses=(click(CHIP),))
