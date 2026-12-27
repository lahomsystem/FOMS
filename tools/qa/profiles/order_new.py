"""새 주문 넣기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 새 주문의 옛 코드를 지울 때 함께 지운다."""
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

SENT = ("FOMS_FIXTURE_SENDS=ok",)
SHEET = click("#erp-order-tab")
PROFILE = AreaProfile(
    page="/add", root="#addOrderForm, #erp-order, #foms-wizard-root", fixture="orders", tests="order_new.txt", away="/erp/completion",
    new_mark="dist/order-new",
    api=(
        ApiRun("read", "order_new_read.txt", NEW_YEAR),
        ApiRun("read-phone", "order_new_read.txt", phone=True),
        ApiRun("read-pg", "order_new_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_new_write.txt"),
        ApiRun("write-pg", "order_new_write.txt", pg=True),
        ApiRun("send", "order_new_send.txt", env=SENT),
        ApiRun("send-pg", "order_new_send.txt", pg=True, env=SENT)),
    screens=(ScreenRun("add", "order_new_screens.txt"),),
    behave=(
        BehaveRun("look", "order_new", ("old_form", "come_back", "steps", "blanks", "products", "plans")),
        BehaveRun("save", "order_new", ("sheet", "sending"))),
    shots=(FIRST, Shot("sheet", "ERP 주문 탭", (SHEET,))),
    presses=(SHEET, fill("#erp-customer-name", "홍길동"), click("#erp-md-rail-add-item")),
    phone_presses=(fill("#wiz-customer-name", "홍길동"), click("#foms-wizard-next")))
