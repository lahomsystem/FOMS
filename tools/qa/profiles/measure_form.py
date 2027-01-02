"""태블릿 실측 양식에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

양식은 눕힌 태블릿에서만 보인다. 저장하는 주소는 다른 구역의 것이라 답을 따로 견주지 않고, 눌러서 저장된 주문을 견준다.
"""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click
from tools.qa.real_orders import plan

CARD = click(".foms-tablet-measure-card", 1)
NEXT_CARD = click(".foms-tablet-measure-card", 2)

PROFILE = AreaProfile(
    page="/erp/measurement",
    root=".foms-tablet-measure-split",
    fixture="measure",
    tests="measure_form.txt",
    new_mark="dist/measure-form.js",
    screens=(ScreenRun("main", "measure_form_screens.txt"),),
    behave=(
        BehaveRun("look", "measure_form", ("lists", "tabs", "cards")),
        BehaveRun("save", "measure_form", ("order_fields", "items", "conversion", "save_and_done", "refused", "leave_unsaved"))),
    shots=(
        FIRST,
        Shot("card", "손님 하나를 고름", (CARD,)),
        Shot("tab", "금액 계산 칸", (click("[data-foms-tmf-tab]", 1),))),
    presses=(
        CARD, click("[data-foms-tmf] summary"), click("[data-foms-tmf-tab]", 1), click("[data-foms-tmf-tab]"), NEXT_CARD,
        click("[data-measure-bucket]")),
    stage_addresses=plan(
        "/erp/measurement", "/erp/measurement?date={today}", "/erp/measurement?date={measured}",
        "/erp/measurement?date={measured}&focus_order={order}", "/api/orders/{order}/structured", most=40))
