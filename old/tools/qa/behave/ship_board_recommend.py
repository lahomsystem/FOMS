"""출고 일정판: 날짜 없는 AS 를 가까운 시공에 넣는 추천 창. 묶음은 `ship_board.py` 의 RUNS 가 부른다."""
from __future__ import annotations

from tools.qa.behave.ship_board_names import PAGE
from tools.qa.behave.tab import Tab

OPEN = "#shipment-as-recommend-btn, [data-shipment-as-recommend-open]"
MODAL = "#shipmentAsRecommendModal"
APPLY, CANCEL = ".js-shipment-as-rec-apply", ".js-shipment-as-rec-cancel"
LIST_API, APPLY_API = "**/as-recommendations", "**/as-recommendations/apply"


def rec_open(tab: Tab) -> None:
    """열고 닫는다. 휴대폰은 '전체'에서만 단추가 보인다."""
    tab.go(f"{PAGE}?ship_view=all")
    if not tab.click(OPEN, ms=2500):
        return
    tab.click(f"{MODAL} .btn-close", ms=1200)
    tab.click(OPEN, ms=2500)
    tab.key("Escape", ms=1200)


def rec_answers(tab: Tab) -> None:
    """추천을 받지 못했을 때 · 추천이 없을 때 · 시공이 없는 날."""
    tab.go(PAGE)
    for name, status, body in (("거절", 500, '{"success":false,"message":"거절 <b>글</b>"}'), ("끊김", 0, ""),
                               ("없음", 200, '{"success":true,"targets":[],"partial":true,"warnings":["시험 알림"]}')):
        tab.answer(LIST_API, status, body)
        tab.click(OPEN, name=name, ms=2000)
        tab.real_answer(LIST_API)
        tab.click(f"{MODAL} .btn-close", ms=1200)
    tab.go(f"{PAGE}?date=2026-12-27", "시공이 없는 날")
    tab.click(OPEN, ms=2000)


def rec_apply(tab: Tab) -> None:
    """추천을 넣고, 넣은 것을 뺀다. 처음 한 번은 거절당한다."""
    tab.go(PAGE)
    if not tab.click(OPEN, ms=2500):
        return
    tab.answer(APPLY_API, 400, '{"success":false,"message":"거절"}')
    tab.click(APPLY, name="안 되는 넣기", ms=1200)
    tab.real_answer(APPLY_API)
    tab.click(APPLY, ms=2500)
    tab.go(PAGE, "넣은 뒤")
    tab.click(CANCEL, ms=2500)
    tab.go(PAGE, "뺀 뒤")
