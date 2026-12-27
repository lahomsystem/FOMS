"""출고 일정판(PC): 날짜 막대 · 찾기 · 옆 창 · 그림과 표로 내보내기. 묶음은 `ship_board.py` 의 RUNS 가 부른다."""
from __future__ import annotations

from tools.qa.behave.ship_board_names import PAGE, refused_and_cut
from tools.qa.behave.tab import Tab

DAYS = ("2026-12-17", "2026-12-27", "2026-12-28", "2026-12-16")
SAVE, TIME = '[data-tablet-sheet-action="shipment-save"]', "[data-tablet-assign-time]"


def blank_cell(order: int) -> str:
    """옆 창을 여는 자리. 대리점 칸에는 누를 것이 없다(첫 칸에는 주문 화면으로 가는 단추가 있다)."""
    return f'#shipment-row-{order} td[data-label^="대리점"]'


def pc_days(tab: Tab) -> None:
    tab.go(PAGE)
    for day in DAYS:
        tab.click(f"#date-{day}", name=f"날 {day}", ms=1500)
    tab.back(ms=1500)
    tab.back(ms=1500)
    tab.forward(ms=1500)
    tab.resize(1300, 900, "좁은 창")


def pc_find(tab: Tab) -> None:
    """찾는 말을 주소로 준다. 바뀜 · 재시공 · 별도 시공이 섞인 결과까지 본다."""
    for word in ("시험손님", "시험손님섞임", "없는말", "%3Cb%3E", ""):
        tab.go(f"{PAGE}?q={word}", f"찾기 {word}")


def pc_drawer(tab: Tab) -> None:
    """옆 창: 줄을 눌러 열고, 화살표로 넘기고, 여러 길로 닫고, 시간을 고쳐 저장한다. 고칠 수 없는 계정은 열고 닫기만 한다."""
    tab.go(PAGE)
    if not tab.click(blank_cell(1), ms=1200):
        return
    for key in ("ArrowDown", "ArrowDown", "ArrowUp"):
        tab.key(key, ms=1000)
    tab.key("Escape")
    tab.click(blank_cell(24), name="AS 줄", ms=1500)
    tab.click("[data-pc-ship-close]")
    tab.click(blank_cell(1), ms=1200)
    tab.click(blank_cell(1), name="같은 줄 다시")
    tab.click(blank_cell(2), ms=1200)
    if not tab.visible(SAVE).count():
        return
    tab.click("[data-tablet-time-chip]", 1)
    tab.click('[data-tablet-sheet-action="sheet-cancel"]')
    tab.click(blank_cell(2), ms=1200)
    tab.click("[data-tablet-time-chip]", 0)
    refused_and_cut(tab, lambda: tab.click(SAVE, name="안 되는 저장", ms=1000))
    tab.click(SAVE, ms=2000)
    tab.click(blank_cell(2), name="저장이 남았는지", ms=1200)


def pc_export(tab: Tab) -> None:
    """그림 만들기는 누른 뒤의 단추와 알림만 본다. 그림의 점까지는 견주지 않는다."""
    tab.go(PAGE)
    tab.click("#btn-export-image", ms=6000)
    tab.click("#btn-reset-column-widths")
    tab.go(f"{PAGE}?date=2026-12-27", "일정이 없는 날")
    tab.click("#btn-export-image", name="내보낼 것 없음", ms=2500)
