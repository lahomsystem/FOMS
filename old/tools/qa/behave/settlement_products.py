"""정산 화면의 제품별 탭: 기간 · 정렬 · 펼치기 · 자판 · 풍선말 · 창 크기. 묶음은 `settlement.py` 의 RUNS 가 부른다.

정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from typing import Callable

from tools.qa.behave.settlement_moves import (
    AWAY, PAGE, count_draws, follow, leave, let_shell_swap, mark_document, note_document, note_draws, preset, tab_button,
)
from tools.qa.behave.tab import Tab

PRODUCTS = f"{PAGE}?tab=products"
ROOT = "[data-foms-settlement-products]"
FAMILY = f"{ROOT} button[data-products-fam]"
SCALE = f"{ROOT} [data-products-trscale]"
OPEN, SUMMARY = tab_button("products"), tab_button("summary")
#: 따로따로 다시 그리는 칸.
PANELS = tuple(f"{ROOT} [data-products-{name}]" for name in ("kpis", "families", "channels", "series", "trend", "unmapped"))
#: 요소마다 마우스를 올리고 초점을 옮겨, 풍선말이 뜨는 요소의 글 · 색 · 자리를 적는다.
TOOLTIPS = r"""() => {
  const out = [], root = document.querySelector('[data-foms-settlement-products]'), tip = root.querySelector('[data-products-tt]');
  const shown = () => tip.classList.contains('s-on');
  const state = () => {
    const box = tip.getBoundingClientRect(), colors = [...tip.querySelectorAll('i')].map(dot => getComputedStyle(dot).backgroundColor).join();
    return [tip.innerText.replace(/\s+/g, ' '), colors, ...[box.left, box.top, box.width, box.height].map(Math.round)];
  };
  [...root.querySelectorAll('*')].filter(el => !tip.contains(el)).forEach((el, n) => {
    const box = el.getBoundingClientRect();
    if (!box.width) return;
    const at = {bubbles: false, clientX: box.left + box.width / 2, clientY: box.top + box.height / 2, pointerType: 'mouse'};
    tip.classList.remove('s-on');
    for (const [name, come, go] of [['마우스', new PointerEvent('pointermove', at), new PointerEvent('pointerleave', at)],
      ['초점', new FocusEvent('focus'), new FocusEvent('blur')]]) {
      el.dispatchEvent(come);
      if (!shown()) continue;
      out.push([n, name, ...state()]);
      el.dispatchEvent(go);
      out.push([n, '뗀 뒤', shown()]);
    }
  });
  return out;
}"""

FOCUSED = """() => {
  const at = document.activeElement;
  return [at.tagName, at.textContent.trim().slice(0, 30), ...[...at.attributes].map(one => one.name + '=' + one.value).sort()];
}"""


def sorter(name: str, value: str) -> str:
    return f'{ROOT} [data-products-{name}="{value}"]'


def open_year(tab: Tab, ready: Callable[[Tab], None] | None = None) -> None:
    """올해로 열어 자료를 많이 보이게 한다. `ready` 는 열기 전에 할 일이다(답 바꾸기)."""
    tab.new_page(PAGE, ready)
    tab.press(preset("this_year"))
    tab.press(OPEN)


def note_tooltips(tab: Tab) -> None:
    tab.note("풍선말", *tab.page.evaluate(TOOLTIPS))


def products_open_ways(tab: Tab) -> None:
    tab.go(PRODUCTS, "주소로 바로")
    for target in (SUMMARY, OPEN):
        tab.click(target)
    tab.go(f"{PRODUCTS}&x=1#abc", "다른 값도 든 주소")


def products_periods(tab: Tab) -> None:
    """탭을 오가고, 이 탭이 안 보일 때와 보일 때 기간을 바꾼다."""
    tab.go(PAGE)
    count_draws(tab, *PANELS)
    for name in ("products", "summary", "products", "analytics", "products", "summary"):
        tab.click(tab_button(name))
        note_draws(tab)
    for name in ("last_month", "last_3_months", "this_year"):
        tab.click(preset(name))
    tab.click(OPEN)
    for name in ("this_month", "last_month", "this_year"):
        tab.click(preset(name))
        note_draws(tab)


def products_sorts(tab: Tab) -> None:
    """제품군을 모두 펼쳤다가 둘을 접고, 정렬과 눈금을 바꾸고, 빈 곳을 누른다."""
    open_year(tab)
    tab.snap("올해", 0)
    count_draws(tab, *PANELS)
    tab.click_each(FAMILY, 30, ms=200)
    tab.click_each(FAMILY, 2, ms=200)
    for name, value in (("sort", "actual"), ("sort", "orders"), ("sort", "orders"), ("sort", "expected"), ("ch", "expected"), ("ch", "actual"),
                        ("se", "expected"), ("se", "actual"), ("tr", "expected"), ("tr", "actual"), ("tr", "both")):
        tab.click(sorter(name, value), ms=200)
        note_draws(tab)
    for _ in range(2):
        tab.click(SCALE, ms=200)
    tab.page.locator(f"{ROOT} [data-products-grid]").click(position={"x": 3, "y": 3})
    tab.snap("빈 곳 누름", 200)
    note_draws(tab)


def products_keys(tab: Tab) -> None:
    open_year(tab)
    tab.page.locator(OPEN).focus()
    for _ in range(90):
        tab.page.keyboard.press("Tab")
        tab.note("초점", tab.page.evaluate(FOCUSED))
    for target, key in ((sorter("sort", "actual"), "Enter"), (sorter("ch", "expected"), "Space"), (sorter("tr", "actual"), "Enter"),
                        (FAMILY, "Enter"), (FAMILY, "Space"), (SCALE, "Space")):
        tab.key(key, on=target, ms=300)


def products_tooltips(tab: Tab) -> None:
    open_year(tab)
    tab.snap("올해", 0)
    note_tooltips(tab)
    for name in ("ch", "se", "tr"):
        tab.click(sorter(name, "expected"))
    note_tooltips(tab)
    for part in (".s-pr-track", ".s-pr-chseg", ".s-pr-chseg-inner", "rect.s-pr-hit"):
        spots = tab.visible(f"{ROOT} {part}")
        for nth in range(min(spots.count(), 3)):
            spots.nth(nth).scroll_into_view_if_needed()
            spots.nth(nth).hover(force=True)
            tab.snap(f"진짜 마우스 {part} {nth}", 100)
    tab.click(SUMMARY)


def products_sizes(tab: Tab) -> None:
    """창 크기 · 글자 크기 · 집중 보기를 바꾼다. 안 보일 때 바뀐 폭은 다시 열 때 맞춰야 한다."""
    open_year(tab)
    count_draws(tab, *PANELS)
    for width in (1200, 700, 400, 1440):
        tab.resize(width, 900, f"창 {width}", 800)
        note_draws(tab)
    tab.press(SUMMARY)
    tab.resize(900, 800, "안 보일 때 바꾼 창", 800)
    for target in (OPEN, '[data-settlement-fs-step="1"]', "[data-settlement-focus]"):
        tab.click(target)
        note_draws(tab)
    tab.key("Escape")
    note_draws(tab)


def products_trips_by_shell(tab: Tab) -> None:
    """세 번 나갔다 온다. 떠난 뒤에 창 크기를 바꿔도 떠난 화면이 일하면 안 된다."""
    tab.new_page(AWAY)
    mark_document(tab)
    let_shell_swap(tab)
    for n in range(3):
        follow(tab, PAGE)
        tab.click(OPEN, name=f"들어옴 {n}")
        note_document(tab)
        count_draws(tab, *PANELS)
        for target in (sorter("sort", "actual"), preset("last_month")):
            tab.click(target)
        tab.resize(1100, 800, "좁은 창")
        note_draws(tab)
        leave(tab)
        tab.resize(1200, 800, f"나간 뒤 창 {n}")
        tab.page.set_viewport_size({"width": 1440, "height": 900})
        tab.page.wait_for_timeout(500)
    tab.page.go_back()
    tab.snap("뒤로", 3500)
    tab.click(OPEN)


SCENES = (products_open_ways, products_periods, products_sorts, products_keys, products_tooltips, products_sizes, products_trips_by_shell)
