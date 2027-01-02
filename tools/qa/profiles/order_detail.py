"""휴대폰 주문 상세에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 휴대폰 주문 상세의 옛 코드를 지울 때 함께 지운다."""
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
from tools.qa.page_steps import click
from tools.qa.real_orders import plan

EXPAND = click(".foms-product-item__expand")

PROFILE = AreaProfile(
    page="/erp/orders/6/mobile",
    root=".foms-detail-page-wrap, .foms-label",
    fixture="orders",
    tests="order_detail.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_detail_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_detail_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "order_detail_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "order_detail_write.txt"),
        ApiRun("write-pg", "order_detail_write.txt", pg=True)),
    screens=(ScreenRun("detail", "order_detail_screens.txt", ("phone", "tablet")),),
    behave=(
        BehaveRun("look", "order_detail", ("reading", "pictures", "label", "timeline")),
        BehaveRun("save", "order_detail", ("approve_refused", "override", "approving"))),
    phone_shots=(FIRST, Shot("item", "제품을 펼치거나 접음", (EXPAND,), optional=True)),
    phone_presses=(EXPAND, EXPAND),
    stage_addresses=plan(
        "/erp/orders/{order}/mobile", "/erp/orders/{order}/mobile?return_to=/erp/construction", "/erp/orders/{order}/label",
        "/api/foms/fragment/order/{order}/timeline", "/api/orders/{order}/qr.svg"))
