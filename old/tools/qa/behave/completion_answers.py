"""완료 화면: 서버가 이상한 답을 줄 때. 묶음은 `completion.py` 의 RUNS 가 부른다.

완료 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import re
from typing import Any

from tools.qa.behave.tab import Tab

PAGE = "/erp/completion"
API = "**/api/orders/completion*"
#: 손님이 적은 글처럼 태그와 따옴표가 섞인 글.
NASTY = "<i>&\"'`</i>"
TEXT_FIELDS = re.compile("name|text|content|note|reason|address|product|memo|filename|worker|installer|detail|title")
#: (이름, 상태, 본문, 꼴). 상태 0 은 끊김이다.
BROKEN = (
    ("500", 500, '{"success":false}', "application/json"),
    ("끊김", 0, "", ""),
    ("글 아님", 200, "<p>", "text/html"),
    ("빈 목록", 200, '{"success":true,"orders":[],"data":{}}', "application/json"),
    ("성공 아님", 200, '{"success":true}', "application/json"),
)


def six_times(answer: dict[str, Any]) -> dict[str, Any]:
    """주문을 여섯 배로 늘린다. 번호와 이름은 서로 다르게 한다."""
    orders = answer["orders"]
    return {**answer, "orders": [{**order, "id": order["id"] + 10000 * n, "customer_name": f"{order.get('customer_name')}{n or ''}"}
                                 for n in range(6) for order in orders]}


def with_nasty_texts(node: Any, field: str = "") -> Any:
    """글이 드는 칸마다 뒤에 `NASTY` 를 붙인다."""
    if isinstance(node, dict):
        return {name: with_nasty_texts(value, name) for name, value in node.items()}
    if isinstance(node, list):
        return [with_nasty_texts(value, field) for value in node]
    return node + NASTY if isinstance(node, str) and TEXT_FIELDS.search(field) else node


def broken(tab: Tab) -> None:
    for name, status, body, kind in BROKEN:
        tab.answer(API, status, body, kind)
        tab.go(PAGE, name)
        tab.go(f"{PAGE}?focus_order=513&from_alert=1", f"{name} 알림")
        tab.real_answer(API)


def nasty(tab: Tab) -> None:
    """탭(관리자의 휴대폰은 날짜)마다 목록을 펴 보고 사진을 연다. PC 는 줄을 골라 옆 칸까지 본다."""
    tab.edit_answer(API, with_nasty_texts)
    tab.go(PAGE)
    if tab.visible("[data-cmp-queue]").count():
        tab.click('[data-cmp-desk-day="all"]')
        for rows in ("[data-cmp-queue] [data-cmp-pick]", "[data-cmp-asbox] [data-cmp-pick]"):
            tab.click_each(rows, 8, ms=150)
        tab.click("[data-cmp-detail] [data-cmp-view]:not(:disabled), [data-cmp-detail] [data-cmp-vview]:not(:disabled)")
        return
    tab.click_each("[data-tab], [data-cmp-day]", 12, ms=700)
    tab.click("[data-cmp-view]:not(:disabled), [data-cmp-vview]:not(:disabled)")
