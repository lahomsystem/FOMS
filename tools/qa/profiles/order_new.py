"""새 주문 넣기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 새 주문의 옛 코드를 지울 때 함께 지운다."""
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
from tools.qa.page_steps import click, fill
from tools.qa.real_orders import Row, json_at, plan, turn

SENT = ("FOMS_FIXTURE_SENDS=ok",)
SHEET = click("#erp-order-tab")


def _drafts(get: Get) -> list[Row]:
    """쓰다 만 새 주문."""
    return [{"draft": one["draft_key"]} for one in turn(json_at(get, "/api/erp/order-draft/list", "data", "drafts"), 8) if one.get("draft_key")]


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
    phone_presses=(fill("#wiz-customer-name", "홍길동"), click("#foms-wizard-next")),
    stage_addresses=plan(
        "/api/erp/order-draft/alimtalk/preview", "/api/erp/order-draft/channel-push/preview", "/add?key={draft}&step=4",
        "/", "/add", "/add?step=2", "/add?open=erp_beta", "/add?open=erp-order", "/api/erp/order-draft",
        "/api/erp/order-draft/list", "/add?key={draft}", "/api/erp/order-draft?key={draft}",
        "/api/erp/order-draft/alimtalk/preview?draft_key={draft}",
        "/api/erp/order-draft/channel-push/preview?draft_key={draft}", more=_drafts, most=40))
