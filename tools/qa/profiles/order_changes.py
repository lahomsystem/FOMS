"""주문 바뀐 내역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 바뀐 내역의 옛 코드를 지울 때 함께 지운다.

이 덩이는 제 화면이 없고 바뀐 내역 창이 실린 주문 수정 화면에서 돈다. 주문 31 에 바뀐 기록이 있다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun
from tools.qa.page_steps import click
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/edit/31",
    root="#erpEditShell",
    fixture="orders",
    tests="order_changes.txt",
    new_mark=None,
    away="/erp/completion",
    presses=(click("#change-history-tab"), click(".foms-change-set button"), click('[data-role="restore-form"] .btn-primary'),
             click('[data-role="restore-form"] .btn-outline-secondary')),
    api=(
        ApiRun("read", "order_changes_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_changes_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_changes_write.txt"),
        ApiRun("write-pg", "order_changes_write.txt", pg=True)),
    behave=(BehaveRun("look", "order_changes", ("reading", "counting")), BehaveRun("save", "order_changes", ("restoring",))),
    # 며칠 전부터 셌는지를 지금 시각에서 거꾸로 세어 적는다. 센 건수는 그대로 견준다.
    without_text=(r'\s*"since": "[^"]*",?',),
    stage_addresses=plan(
        "/api/orders/{order}/events?event_type=DRAWING_ASSIGNEE_SET,STAGE_CHANGED&limit=3",
        "/api/orders/change-reason-stats", "/api/orders/change-reason-stats?days=1",
        "/api/orders/change-reason-stats?days=9999", "/api/orders/change-reason-stats?days=x",
        "/api/orders/change-reason-codes", "/api/me/change-events", "/api/me/change-events?limit=1",
        "/api/orders/{order}/events", "/api/orders/{order}/events?limit=2",
        "/api/orders/{order}/events?event_type=STAGE_CHANGED", "/api/orders/{order}/field-changes",
        "/api/orders/{order}/change-events", "/api/orders/{order}/change-events?limit=1"))
