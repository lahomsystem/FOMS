"""네이버 작업대의 읽기 화면에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re
from functools import cache

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import click, fill, key, narrow

#: 네이버 기능 스위치를 모두 끈 판.
OFF = tuple(f"FOMS_NAVER_{name}_ENABLED=0" for name in (
    "PARTIAL_CLAIM", "BULK_DISPATCH", "RETURN_REJECT", "CANCEL_APPROVE", "RETURN_APPROVE"))
#: 다른 탭으로 넘어갈 때 잠깐 도는 표시. 찍는 때에 따라 남아 있기도 해서 견주지 않는다.
SPINNER = (".spinner-border.spinner-border-sm.text-primary",)
FIND = "#wb-find"
DESK = "/admin/naver-ingest/triage"
#: 스테이징에서 하나씩 열어 볼 집의 수.
HOUSES = 30


@cache
def houses(get: Get) -> tuple[str, ...]:
    """스테이징 작업대에 떠 있는 집의 연결 번호를 고르게 고른다. 준비물의 번호는 거기에 없다."""
    found = list(dict.fromkeys(re.findall(r'data-group-id="(\d+)"', get(DESK)[1])))
    return tuple(found[::max(1, len(found) // HOUSES)][:HOUSES])


def stage_addresses(get: Get) -> list[str]:
    """목록을 거르는 주소와, 작업대에 떠 있는 집마다 여는 창. '나만 보기'는 남아 있으므로 맨 끝에 묻고 푼다."""
    works = [f"{DESK}?tab=work{more}" for more in ("", "&f=place", "&f=rel", "&f=claim", "&s=due", "&s=new")]
    past = [f"{DESK}?tab=all{more}" for more in ("", "&page=2", "&status=LINKED", "&status=PENDING_REVIEW", "&rel=ADDON_REPAY",
                                                "&place=PENDING", "&dispatch=PENDING", "&q=010")]
    opened = [f"{DESK}/{what}?link_id={house}" for house in houses(get) for what in ("pane", "detail", "fulfillment-state")]
    plans = [f"/admin/naver-ingest/{house}/claim-plan?action={what}" for house in houses(get)[:10] for what in ("cancel", "return")]
    return [*works, *past, *opened, *plans, f"{DESK}/pending-count", f"{DESK}?tab=work&mine=1", f"{DESK}?tab=work&mine=0"]


PROFILE = AreaProfile(
    page=DESK,
    stage_addresses=stage_addresses,
    root=".naver-workbench",
    fixture="naver_ingest",
    tests="naver_desk.txt",
    new_mark="dist/naver-desk.js",
    api=(
        ApiRun("read", "naver_desk_read.txt"),
        ApiRun("read-pg", "naver_desk_read.txt", pg=True),
        ApiRun("read-phone", "naver_desk_read.txt", phone=True),
        ApiRun("read-new-year", "naver_desk_read.txt", NEW_YEAR),
        ApiRun("off", "naver_desk_off.txt", env=OFF)),
    screens=(
        ScreenRun("desk", "naver_desk_screens_pc.txt", ("pc", "tablet"), without=SPINNER),
        ScreenRun("phone", "naver_desk_screens_phone.txt", ("phone",), without=SPINNER),
        ScreenRun("windows", "naver_act_screens_pc.txt", ("pc", "tablet"), without=SPINNER),
        ScreenRun("phone-windows", "naver_act_screens_phone.txt", ("phone",), without=SPINNER),
        ScreenRun("history", "naver_screens_pc.txt", ("pc", "tablet"), without=SPINNER),
        ScreenRun("phone-history", "naver_screens_phone.txt", ("phone",), without=SPINNER)),
    behave=(
        BehaveRun("lists", "naver_desk", ("lists", "find", "unfold", "pick_houses")),
        BehaveRun("houses", "naver_desk", ("open_houses", "seek", "refuse", "broken")),
        BehaveRun("phone", "naver_desk", ("phone_lists", "phone_layers", "phone_sheets")),
        # 처리 창과 수집 관리의 스크립트도 이 화면이 싣는다. 받는 주소는 옛 코드인 채로 눌러 본다.
        BehaveRun("send", "naver_act", ("empty_boxes", "reject_words", "order_steps", "money_back", "answers")),
        BehaveRun("tidy", "naver_act", ("attach", "many_at_once", "lone_orders", "old_payments")),
        BehaveRun("phone-send", "naver_act", ("phone_steps", "phone_money")),
        BehaveRun("history", "naver", ("old_address", "filters", "find", "details")),
        BehaveRun("manage", "naver", ("expiry", "collect", "backfill")),
        BehaveRun("phone-manage", "naver", ("phone_history", "phone_manage"))),
    shots=(
        FIRST,
        Shot("ghost", "짝 없는 주문을 폄", (click("summary.wb-ghost__head"),)),
        Shot("house", "집 하나를 엶", (click(".wb-row", 1),)),
        Shot("bulk", "모두 고름", (click("#wb-pick-all"),)),
        Shot("claim", "취소 · 반품만", (click('.wb-chip[data-filter="claim"]'),)),
        Shot("history", "이력", (click('.wb-tab[data-tab="all"]'),))),
    phone_shots=(
        FIRST,
        Shot("alerts", "알릴 일을 폄", (click("#wb-alerts-toggle"),)),
        Shot("house", "집 하나를 엶", (click(".wb-row", 1),)),
        Shot("more", "더 할 일", (click("#wb-more-open"),))),
    presses=(
        click(".wb-row", 1), click(".wb-row", 3), click('.wb-chip[data-filter="place"]'), click('.wb-chip[data-filter="all"]'),
        click('.wb-sort[data-sort="due"]'), click('.wb-sort[data-sort="new"]'), fill(FIND, "시험"), fill(FIND, ""),
        click("#wb-pick-all"), click("#wb-bulk-clear"), narrow(-240), narrow(240),
        click('.wb-tab[data-tab="all"]'), click('.wb-tab[data-tab="work"]')),
    phone_presses=(
        click("#wb-alerts-toggle"), click(".wb-row", 1), click("#wb-layer-next"), click("#wb-layer-prev"), click("#wb-more-open"),
        key("Escape"), click("#wb-pane-back"), click('.wb-chip[data-filter="claim"]'), click('.wb-chip[data-filter="all"]')))
