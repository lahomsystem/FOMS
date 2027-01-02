"""주문 보류. 현황판과 주문 수정 화면에서 보류를 걸고, 기다리기로 하고, 푼다.

작업 시트의 보류는 `production_sheet.py` 에 있다. 스위치 `FOMS_ORDER_HOLD` 를 켜야 보인다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import STEADY, UNSEEN
from tools.qa.behave.my_tasks import STILL
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

LOOK = Look(page="/erp/dashboard", screen=Screen(
    whole=("dialog[open]", "[class^=hd-]", ".foms-hold-tag", "[data-hold-do]", "[data-hold-order]", ".modal.show"), texts=("main",),
    unseen=(*UNSEEN, "data-board-filter", "data-hold-filter"), styled=True), quiet=("favicon", "/api/notices", "notif"), rest=900)
HOLD, FREE, OK, REASON = '[data-hold-do="hold"]', '[data-hold-do="free"]', '[data-press="ok"]', "label.hd-r"
#: 보류 단추가 보이는 주문(`--data board`). 현황판 첫 쪽에서 단추가 달린 첫 주문과 같다.
ORDER = 198


def _hold_and_free(tab: Tab, path: str) -> None:
    tab.context.add_init_script(STEADY.replace("SEED", "11"))
    tab.page.add_init_script(STILL)
    tab.go(path)
    tab.click(HOLD, name="보류 창", ms=1500)
    tab.key("Escape", name="Esc")
    tab.click(HOLD, name="다시 보류 창", ms=1500)
    tab.click(REASON, 0, name="까닭 첫째")
    tab.click(REASON, 1, name="까닭 둘째")
    if tab.visible("#hd-memo").count():
        tab.page.fill("#hd-memo", "CLAUDE-TEST 메모")
    tab.click(OK, name="보류하기", ms=4000)
    tab.reload()
    tab.click(FREE, name="보류 푸는 창", ms=1500)
    tab.click('[data-press="more"]', name="더 기다리기", ms=1200)
    tab.key("Escape", name="Esc")
    tab.click(FREE, name="다시 푸는 창", ms=1500)
    tab.click(OK, name="보류 풀기", ms=4000)


def hold_on_board(tab: Tab) -> None:
    """현황판에서 걸고 푼다."""
    _hold_and_free(tab, "/erp/dashboard")


def hold_on_order(tab: Tab) -> None:
    """주문 수정 화면에서 걸고 푼다."""
    _hold_and_free(tab, f"/edit/{ORDER}")


RUNS = [Run("admin", size, act) for size in ("pc", "tablet", "phone") for act in (hold_on_board, hold_on_order)]
