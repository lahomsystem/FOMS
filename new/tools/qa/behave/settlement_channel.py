"""정산 화면의 네이버 정산 탭: 장부 · 쪽 · 찾기 · 내보내기 차림표 · 풍선말 · 보류 칸 · 창 폭 · 기간. 묶음은 `settlement.py` 의 RUNS 가 부른다.

정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.settlement_moves import (
    AWAY, PAGE, follow, let_shell_swap, mark_document, note_document, preset, tab_button, type_dates,
)
from tools.qa.behave.tab import Tab

CHANNEL = f"{PAGE}?tab=channel"
ROOT = "[data-settlement-ch-root]"
UNIT, BASIS, TYPE, SEARCH, MENU, SYNC = (f"[data-settlement-ch-{name}]" for name in ("granularity", "basis", "type", "q", "export-btn", "sync-btn"))
HOLDBACK = '[data-settlement-ch-kpi="holdback"]'
NEXT_PAGE = '.s-ch-page:text-is("▸")'
OPEN, SUMMARY = tab_button("channel"), tab_button("summary")
LAST_MONTH, THREE_MONTHS, YEAR = map(preset, ("last_month", "last_3_months", "this_year"))
#: 막대마다 두 자리를 마우스로 짚거나 초점을 옮겨, 풍선말의 글과 자리와 함께 켜진 막대를 적는다.
TOOLTIPS = r"""byFocus => {
  const out = [], root = document.querySelector('[data-settlement-ch-root]');
  const tip = () => {
    const box = root.querySelector('.s-ch-tip');
    return box && [box.className.trim(), box.innerHTML.replace(/<!--.*?-->/g, ''), box.style.getPropertyValue('--s-ch-tip-x'), box.style.getPropertyValue('--s-ch-tip-y')];
  };
  for (const host of ['#foms-settle-ch-daily', '#foms-settle-ch-waterfall'].map(name => document.querySelector(name))) {
    host.scrollIntoView({block: 'center'});
    for (const spot of host.querySelectorAll('.s-ch-ghit')) {
      if (byFocus) {
        spot.focus({preventScroll: true});
        out.push([tip(), [...host.querySelectorAll('.s-ch-cgrp')].map(bar => bar.getAttribute('class')).join()]);
        spot.blur();
        out.push(tip());
        continue;
      }
      const box = spot.getBoundingClientRect();
      for (const [x, y] of [[box.left + box.width / 2, box.top + 40], [box.left + 1, box.bottom - 3]]) {
        spot.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, clientX: x, clientY: y, pointerType: 'mouse'}));
        out.push([Math.round(x), Math.round(y), tip(), host.querySelectorAll('.s-ch-on').length]);
        spot.dispatchEvent(new PointerEvent('pointerleave', {bubbles: true}));
        out.push(tip() && tip()[0]);
      }
    }
  }
  return out;
}"""


def ledger(name: str) -> str:
    """장부: case(건별) · commission(수수료) · vat(부가세) · exceptions(예외)."""
    return f'[data-settlement-ch-ledger="{name}"]'


def page_button(number: int) -> str:
    return f'[data-settlement-ch-page="{number}"]'


def note_tooltips(tab: Tab, by_focus: bool = False) -> None:
    tab.note("초점 풍선말" if by_focus else "풍선말", *tab.page.evaluate(TOOLTIPS, by_focus))


def channel_conditions(tab: Tab) -> None:
    """장부마다 고를 수 있는 축과 유형을 모두 골라 본다."""
    tab.go(CHANNEL)
    for unit in ("week", "month", "day"):
        tab.pick(UNIT, unit)
    tab.click(LAST_MONTH)
    for book in ("case", "commission", "vat"):
        if book != "case":
            tab.click(ledger(book))
        for basis in ("complete", "basis", "pay", "expect"):
            if tab.page.locator(f'{BASIS} option[value="{basis}"]').is_disabled():
                tab.note(f"{book} 장부에서 잠긴 축", basis)
            else:
                tab.pick(BASIS, basis, f"{book} 축 {basis}")
        kinds = tab.page.locator(TYPE).evaluate("box => [...box.options].map(option => option.value)")
        for kind in [*kinds[1:], ""]:
            tab.pick(TYPE, kind, f"{book} 유형 {kind}")


def channel_ledger_changes(tab: Tab) -> None:
    """그 장부에 없는 축을 고른 채 장부를 옮긴다. 서버가 축을 되돌린다."""
    tab.go(CHANNEL)
    tab.click(LAST_MONTH)
    for basis, books in (("pay", ("commission", "case")), ("complete", ("vat", "exceptions", "exceptions", "vat", "exceptions", "commission"))):
        tab.pick(BASIS, basis)
        for book in books:
            tab.click(ledger(book))


def channel_pages(tab: Tab) -> None:
    tab.go(CHANNEL)
    tab.click(THREE_MONTHS)
    for target in (page_button(2), page_button(3), NEXT_PAGE, page_button(6)):
        if tab.visible(target).count():
            tab.click(target)
    for target in ('[data-settlement-ch-page][aria-current="page"]', ledger("exceptions"), ledger("case"), NEXT_PAGE):
        tab.click(target)
    tab.pick(UNIT, "month", "단위를 바꾸면 첫 쪽으로")


def channel_search(tab: Tab) -> None:
    """글자를 치는 동안에는 묻지 않고 멈춘 뒤에 묻는다. 찾는 말은 내보내기 주소에도 들어간다."""
    tab.go(CHANNEL)
    tab.click(LAST_MONTH)
    tab.press(SEARCH, ms=0)
    tab.page.keyboard.type("match", delay=60)
    tab.snap("치는 중", 250)
    tab.snap("멈춘 뒤", 1200)
    tab.key("Space")
    tab.key("Backspace")
    tab.page.keyboard.type("ed04")
    tab.key("Enter")
    tab.key("Enter")
    tab.click(MENU, name="찾는 중에 연 차림표")
    tab.key("Escape")
    for word in ("", "없는이름"):
        tab.page.locator(SEARCH).fill(word)
        tab.snap(f"찾기 {word!r}", 1200)
    for target in (ledger("exceptions"), MENU, ledger("commission")):
        tab.click(target)
    tab.press(SEARCH, ms=0)
    tab.page.keyboard.type("MATCHED")
    tab.page.wait_for_timeout(1200)
    tab.pick(TYPE, 1, "수수료에서 찾고 유형까지")
    tab.click(MENU)


def channel_menu(tab: Tab) -> None:
    """내보내기 차림표를 여닫고, 여섯 가지를 차례로 받는다."""
    tab.go(CHANNEL)
    tab.click(MENU)
    for _ in range(7):
        tab.key("Tab", ms=150)
    for outside in (MENU, "#foms-settle-ch-kpi", ".s-tabs-meta"):
        tab.press(MENU)
        tab.click(outside, name=f"연 채 {outside} 누름")
    tab.click(MENU)
    tab.key("Escape")
    tab.key("Escape")
    tab.answer("**/export.csv**", 204, "")
    for nth in range(6):
        if tab.page.locator(MENU).get_attribute("aria-expanded") == "false":
            tab.press(MENU)
        tab.click(".s-ch-export-item", nth)


def channel_tooltips(tab: Tab) -> None:
    for name, period in (("이번 달", ""), ("석 달", THREE_MONTHS), ("올해", YEAR)):
        tab.new_page(CHANNEL)
        if period:
            tab.press(period)
        for unit in ("day", "week", "month"):
            tab.pick(UNIT, unit, f"{name} {unit}")
            note_tooltips(tab)
            note_tooltips(tab, by_focus=True)


def channel_holdback(tab: Tab) -> None:
    """보류 칸은 누르거나 Enter · 빈칸 글쇠로 여닫고, 자료를 다시 받아도 열린 채다."""
    tab.go(CHANNEL)
    tab.click(THREE_MONTHS)
    tab.page.locator(HOLDBACK).focus()
    for key in ("Enter", "Space", "Space", "a"):
        tab.key(key, ms=150)
    tab.pick(UNIT, "week", "다시 받아도 열린 채")
    tab.click(HOLDBACK)


def channel_sizes(tab: Tab) -> None:
    tab.go(CHANNEL)
    tab.click(ledger("commission"))
    tab.page.evaluate("scrollTo(0, 0)")  # 굴린 채로 폭을 바꾸면 브라우저가 맞추는 자리가 1px 씩 오르내린다
    for width, height in ((1200, 800), (1000, 700), (700, 900), (390, 844), (1440, 900)):
        tab.resize(width, height, f"창 {width}")
    tab.click(SUMMARY)
    tab.resize(1100, 800, "안 보일 때 바꾼 창")
    tab.click(OPEN)


def channel_periods(tab: Tab) -> None:
    """이 탭을 열기 전과 다른 탭에 있을 때 기간을 바꾸고, 날짜를 직접 넣는다."""
    tab.go(PAGE)
    for target in (LAST_MONTH, OPEN, SUMMARY, YEAR, OPEN, OPEN):
        tab.click(target)
    for first, last in (("2026-10-12", "2026-10-13"), ("2026-10-31", "2026-10-01"), ("2020-01-01", "2020-01-31"), ("2026-11-20", "2026-11-20")):
        type_dates(tab, first, last)


def channel_trips_by_shell(tab: Tab) -> None:
    """세 번 나갔다 온다. 동기화를 지켜보다 떠나면 그 뒤로는 묻지 않아야 한다."""
    tab.new_page(AWAY)
    mark_document(tab)
    let_shell_swap(tab)
    for n in range(3):
        follow(tab, PAGE)
        tab.click(OPEN, name=f"들어옴 {n}")
        note_document(tab)
        for target in (LAST_MONTH, ledger("commission"), MENU):
            tab.click(target)
        tab.resize(1200, 800, "좁은 창")
        tab.page.set_viewport_size({"width": 1440, "height": 900})
        follow(tab, AWAY)
        tab.snap(f"나감 {n}", 0)
    follow(tab, PAGE)
    tab.press(OPEN)
    tab.press(SYNC)
    follow(tab, AWAY)
    tab.forget()
    tab.snap("동기화 도중에 나간 뒤", 11_000)


SCENES = (
    channel_conditions, channel_ledger_changes, channel_pages, channel_search, channel_menu, channel_tooltips, channel_holdback, channel_sizes,
    channel_periods, channel_trips_by_shell)
