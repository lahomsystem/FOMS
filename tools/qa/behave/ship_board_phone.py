"""출고 일정판(휴대폰): 내 주문과 전체 · 날짜 칩 · 찾기 · 세부 창 · 시공자와 상차 저장. 묶음은 `ship_board.py` 의 RUNS 가 부른다."""
from __future__ import annotations

from tools.qa.behave.ship_board_names import CELL, CLOSE, NAME, PAGE, refused_and_cut
from tools.qa.behave.tab import Tab

ALL = f"{PAGE}?ship_view=all"
TAB, CHIP, ROW = ".ship-ph-tab", ".ship-ph-chip", "[data-ship-ph-row]"
DRAWER, SHUT = "[data-ship-ph-drawer]", "button[data-ship-ph-close]"
EDIT = "[data-shipment-mobile-edit-trigger]"


def row_of(order: int) -> str:
    return f'[data-ship-ph-row="{order}"]'


def find(tab: Tab, word: str) -> None:
    box = tab.page.locator(".ship-ph-find__q").first
    box.fill(word)
    box.press("Enter")
    tab.snap(f"찾기 {word}", 1500)


def phone_tabs(tab: Tab) -> None:
    """내 주문 · 전체 · 찾기."""
    tab.go(PAGE)
    for nth in (1, 0, 1):
        tab.click(TAB, nth, ms=1500)
    find(tab, "시험손님섞임")
    tab.click(TAB, 0, "찾는 채 내 주문", 1500)
    find(tab, "없는말")
    tab.click(".ship-ph-find__x", ms=1500)
    tab.back(ms=1500)


def phone_days(tab: Tab) -> None:
    """날짜 칩 · 오늘 · 다른 날 · 그림으로 내보내기."""
    tab.go(ALL)
    # 옆 날짜를 미리 받는 일과 설정을 읽는 일이 겹쳐 차례가 때마다 바뀐다. 무엇을 읽었는지는 적고 차례만 보지 않는다.
    for target, nth, name in ((CHIP, 1, "다음 날 칩"), (CHIP, 2, "그다음 칩"), (".ship-ph-today", 0, "오늘")):
        if tab.press(target, nth, ms=0):
            tab.snap(name, 1500, merge=PAGE)
    tab.page.locator("[data-ship-ph-other-date]").first.evaluate(
        "box => { box.value = '2026-12-28'; box.dispatchEvent(new Event('change', {bubbles: true})); }")
    tab.snap("다른 날", 1800, merge=PAGE)
    tab.go(ALL)
    tab.click(".js-shipment-export-trigger", ms=6000)


def phone_mine(tab: Tab) -> None:
    """시공자와 프리랜서는 제 주문만 본다."""
    tab.go(PAGE)
    for nth in range(min(3, tab.visible(ROW).count())):
        tab.click(ROW, nth, ms=1500)
        tab.key("Escape", ms=900)
    find(tab, "시험손님")


def phone_detail(tab: Tab) -> None:
    """세부 창: 열기 · 도면 · 닫는 길 셋."""
    tab.go(ALL)
    if not tab.click(row_of(1), ms=1500):
        return
    tab.click("[data-ship-ph-drawings]", ms=1500)
    tab.key("Escape", ms=900)
    tab.click(ROW, 1, ms=1500)
    tab.page.mouse.click(190, 20)
    tab.snap("바깥 누름", 900)
    tab.click(ROW, 2, ms=1500)
    tab.click(SHUT, ms=900)


def save_load(tab: Tab, name: str, ms: int) -> None:
    """눌리지 않은 상차지를 고른 뒤 저장한다. 거절당하면 고른 것이 풀리므로 부를 때마다 다시 고른다."""
    other = f'{DRAWER} [data-load-pick][aria-pressed="false"]'
    if not tab.visible(other).count():
        tab.click(row_of(9), ms=1500)
    tab.click(other)
    tab.click("[data-load-save]", name=name, ms=ms)


def phone_save(tab: Tab) -> None:
    """세부 창에서 시공자와 상차지를 고쳐 저장한다."""
    tab.go(ALL)
    tab.click(row_of(6), ms=1500)
    if tab.click(f"{DRAWER} {CELL}"):
        tab.click(CLOSE)
        tab.click(f"{DRAWER} {CELL}")
        tab.click(NAME, 1, "시공자 고름", 2000)
    tab.go(ALL, "시공자 저장 뒤")
    tab.click(row_of(9), ms=1500)
    for target, nth in (("[data-load-pick]", 1), ("[data-load-pick]", 0), ("[data-load-all]", 1)):
        tab.click(f"{DRAWER} {target}", nth)
    tab.go(ALL, "고르다 만 상차")
    refused_and_cut(tab, lambda: save_load(tab, "안 되는 상차 저장", 1000))
    save_load(tab, "상차 저장", 2000)
    tab.go(ALL, "상차 저장 뒤")


def phone_edit(tab: Tab) -> None:
    """세부 창 아래 단추로 여는 고치는 창."""
    submit = "[data-shipment-mobile-edit-submit]"
    tab.go(ALL)
    tab.click(row_of(6), ms=1500)
    if not tab.click(EDIT, ms=1000):
        return
    refused_and_cut(tab, lambda: tab.click(submit, name="안 되는 저장", ms=1000))
    tab.click(submit, ms=2500)
