"""출고 일정판(태블릿 가로): 날짜 막대 · 찾기와 더보기 · 품목 펼침 · 옆 창. 묶음은 `ship_board.py` 의 RUNS 가 부른다."""
from __future__ import annotations

from tools.qa.behave.ship_board_names import PAGE, TABLET_ROW, refused_and_cut
from tools.qa.behave.ship_board_pc import SAVE
from tools.qa.behave.tab import Tab


def customer(order: int) -> str:
    """옆 창을 여는 자리. 이 칸에는 단추가 없다."""
    return f"{TABLET_ROW}{order} .foms-tablet-shipgrid__agency"


def tab_days(tab: Tab) -> None:
    """날짜 막대: 앞뒤로 넘기기 · 날 고르기 · 돌아가기."""
    tab.go(PAGE)
    for nth in range(min(2, tab.visible("[data-ship-days-nav]").count())):
        tab.click("[data-ship-days-nav]", nth)
    for day in ("2026-12-17", "2026-12-18", "2026-12-16"):
        tab.click(f'[data-ship-day="{day}"]', name=f"날 {day}", ms=1500)
    tab.back(ms=1500)
    tab.resize(1100, 771, "좁은 태블릿")


def tab_tools(tab: Tab) -> None:
    tab.go(PAGE)
    for nth in (0, 1):
        tab.click("[data-ship-expand]", nth)
    tab.click("[data-ship-expand]", name="다시 접음")
    tab.click("[data-ship-search-toggle]")
    tab.click("[data-ship-search-toggle]", name="찾기 닫음")
    tab.click("[data-ship-more-toggle]")
    tab.click("[data-ship-cap-toggle]")
    if not tab.visible("#foms-ship-more-menu").count():
        tab.click("[data-ship-more-toggle]")
    tab.click("#foms-ship-more-menu .js-shipment-export-trigger", ms=6000)


def tab_sheet(tab: Tab) -> None:
    """옆 창: 열기 · 다른 줄 · 그만두기 · 시간 고쳐 저장."""
    tab.go(PAGE)
    if not tab.click(customer(1), ms=1500):
        return
    tab.click(customer(24), name="AS 줄", ms=1500)
    tab.click(customer(6), ms=1500)
    tab.click("[data-tablet-time-chip]", 1)
    tab.click('[data-tablet-sheet-action="sheet-cancel"]')
    tab.click(customer(6), ms=1500)
    tab.click("[data-tablet-time-chip]", 0)
    tab.page.locator("[data-tablet-assign-memo]").first.fill("시험 메모")
    refused_and_cut(tab, lambda: tab.click(SAVE, name="안 되는 저장", ms=1000))
    # 저장하면 표를 새로 받아 그린다. 다 그리기 전에 적으면 굴린 자리와 날짜 단추가 달라진다.
    tab.click(SAVE, ms=5000)
    tab.reload("저장이 남았는지")
