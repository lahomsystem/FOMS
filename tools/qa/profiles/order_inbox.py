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
    Get,
    ScreenRun,
)
from tools.qa.page_steps import click
from tools.qa.real_orders import Row, json_at, order_numbers, plan, turn

#: 실제 자료에 제안이 하나도 없으면 누를 칩이 없다.
CHIP = "[data-graft-slot]:not([hidden])"


def _cards(get: Get) -> list[Row]:
    """받은 편지함의 제안과 그 주문. `some` 은 여러 주문을 한꺼번에 물을 때 쓴다."""
    cards = turn(json_at(get, "/api/erp-actions/inbox?status=all", "data", "cards"), 20)
    numbers = order_numbers(get)
    some = [{"some": ",".join(numbers[start:start + 5])} for start in range(0, len(numbers), 5)]
    return [*({"card": card["id"], "order": card["order_id"]} for card in cards if card.get("order_id")),
            *({"order": number} for number in numbers[:20]), *some]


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
    phone_presses=(click(CHIP),),
    stage_addresses=plan(
        "/api/erp-actions/badge", "/api/erp-actions/inbox", "/api/erp-actions/inbox?status=all",
        "/api/erp-actions/inbox?limit=2", "/api/erp-actions/open", "/api/erp-actions/open?order_ids={some}",
        "/api/erp-actions/proposals/{card}", "/api/orders/{order}/events", more=_cards, most=50))
