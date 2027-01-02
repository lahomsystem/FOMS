"""주문 고치기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 고치기의 옛 코드를 지울 때 함께 지운다."""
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

SUMMARY, ESTIMATE, SHEET = (click(spot) for spot in (
    "#erp-md-rail-summary-btn", "#erp-estimate-tab", "#erp-order-tab"))
CALENDAR = click("#erp-measurement-date-open")

PROFILE = AreaProfile(
    page="/edit/8",
    root="#erpEditShell",
    fixture="orders",
    tests="order_edit.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_edit_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_edit_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_edit_write.txt"),
        ApiRun("write-pg", "order_edit_write.txt", pg=True)),
    # 새 화면이 스크립트에 넘길 값을 두는 보이지 않는 칸은 빼고 견준다
    screens=(ScreenRun("sheet", "order_edit_screens.txt", without=("#edit-order-page",)),),
    behave=(
        BehaveRun("look", "order_edit", ("tabs", "switches", "calendars", "windows", "plain", "phone_send")),
        BehaveRun("save", "order_edit", ("typing", "items", "money", "words", "refused", "phone_sheet", "phone_items", "phone_money"))),
    shots=(
        FIRST, Shot("summary", "전체 항목 요약", (SUMMARY,)), Shot("calendar", "실측일 달력", (CALENDAR,)),
        Shot("estimate", "견적서", (ESTIMATE,), optional=True)),
    phone_shots=(FIRST, Shot("estimate", "견적서", (ESTIMATE,), optional=True)),
    presses=(SUMMARY, ESTIMATE, SHEET, CALENDAR, fill("#erp-notes", "비고를 적음")),
    phone_presses=(ESTIMATE, SHEET, fill("#erp-notes", "비고를 적음")),
    stage_addresses=plan(
        "/erp/orders/{order}",
        "/edit/{order}", "/edit/{order}?open=erp-order", "/edit/{order}?open=erp-order&return_to=/erp/dashboard",
        "/edit/{order}?return_to=/", "/api/foms/fragment/order/{order}/edit", "/api/orders/{order}/events", most=36))
