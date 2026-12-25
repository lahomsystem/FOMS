"""정산 화면의 틀(탭 줄 · 기간 · 글자 크기 · 집중 보기)과 요약 · 분석 탭. 묶음은 `settlement.py` 의 RUNS 가 부른다.

정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.settlement_moves import (
    AWAY, PAGE, count_draws, delay_answers, follow, leave, let_shell_swap, mark_document, note_document, note_draws, preset, tab_button, type_dates,
)
from tools.qa.behave.tab import Tab

TABS = ("ops", "analytics", "products", "channel", "commission", "installer-pay")
SUMS = "**/api/settlement/aggregates*"
BIGGER, SMALLER, FOCUS = '[data-settlement-fs-step="1"]', '[data-settlement-fs-step="-1"]', "[data-settlement-focus]"
#: (이름, 상태, 본문). 상태 0 은 끊김이다.
BROKEN = (
    ("500", 500, '{"success":false,"error":"시험 오류"}'),
    ("글 아님", 502, "<html>"),
    ("끊김", 0, ""),
    ("막힘", 403, '{"success":false}'),
    ("빈 답", 200, '{"success":true,"data":null}'),
    ("빈 자료", 200, '{"success":true,"data":{"kpi":{"completed_count":0}}}'),
)
#: 막대와 줄마다, 그래프는 스물다섯 자리를 위아래로 짚어 풍선말의 글과 자리를 적는다.
TOOLTIPS = r"""() => {
  const out = [], tip = document.querySelector('#foms-settle-tooltip');
  const point = (el, x, y) => {
    const at = {bubbles: true, clientX: x, clientY: y, pointerType: 'mouse'};
    el.dispatchEvent(new PointerEvent('pointermove', at));
    out.push([Math.round(x), Math.round(y), tip.className, tip.innerHTML.replace(/<!--.*?-->/g, '').replace(/\s+/g, ' '), tip.style.left, tip.style.top]);
    el.dispatchEvent(new PointerEvent('pointerleave', at));
    out.push(tip.className);
  };
  for (const el of document.querySelectorAll('.s-chseg,.s-chseg-inner,.s-stage-row,.s-brow')) {
    const box = el.getBoundingClientRect();
    if (box.width) point(el, box.left + box.width / 2, box.top + box.height / 2);
  }
  for (const chart of document.querySelectorAll('.s-chart-host svg')) {
    chart.scrollIntoView({block: 'center'});
    const box = chart.getBoundingClientRect();
    if (!box.width) continue;
    for (let i = 0; i <= 24; i++) for (const part of [.3, .6]) {
      const x = box.left + box.width * i / 24, y = box.top + box.height * part, el = document.elementFromPoint(x, y);
      if (el && chart.contains(el)) point(el, x, y);
    }
  }
  return out;
}"""


def summary_open_by_address(tab: Tab) -> None:
    for name in ("summary", *TABS, "nope"):
        tab.go(f"{PAGE}?tab={name}", f"주소 tab={name}")
    tab.go(f"{PAGE}?tab=products&x=1#abc", "다른 값도 든 주소")
    tab.click(tab_button("summary"))


def summary_press_tabs(tab: Tab) -> None:
    tab.go(PAGE)
    for name in (*TABS, "summary", *TABS):
        tab.click(tab_button(name))
    tab.reload()


def summary_tab_keys(tab: Tab) -> None:
    tab.go(PAGE)
    tab.page.locator(tab_button("summary")).focus()
    for key in ("ArrowRight", "ArrowRight", "End", "ArrowRight", "ArrowLeft", "Home", "a"):
        tab.key(key)


def summary_font_and_focus(tab: Tab) -> None:
    """글자 크기와 집중 보기는 기기에 남아 다시 열어도 그대로다."""
    tab.go(PAGE)
    for target in (BIGGER, BIGGER, FOCUS):
        tab.click(target)
    tab.reload("크게 하고 집중한 채 새로고침")
    tab.key("Escape")
    tab.key("Escape")
    tab.reload("집중을 푼 뒤 새로고침")
    for button, name in ((SMALLER, "가장 작게"), (BIGGER, "가장 크게")):
        for _ in range(20):
            if tab.page.locator(button).is_enabled():
                tab.press(button, ms=80)
        tab.snap(name)


def handle(tab: Tab) -> None:
    """기간 · 견주기 · 누적 · 글자 크기 · 집중 · 창 크기 · 탭을 한 바퀴 만진다."""
    for target in (preset("last_month"), "[data-settlement-compare]", "[data-settlement-cumulative]", BIGGER, FOCUS):
        tab.click(target)
    tab.key("Escape")
    count_draws(tab, ".s-chart-host")
    tab.resize(1200, 800, "좁은 창")
    note_draws(tab)
    tab.page.set_viewport_size({"width": 1440, "height": 900})
    tab.page.wait_for_timeout(700)
    for name in TABS:
        tab.click(tab_button(name))


def go_back(tab: Tab, name: str, forward: bool = False) -> None:
    """뒤로(또는 앞으로) 간다. 화면을 통째로 읽으면 다 뜰 때까지 기다린다."""
    (tab.page.go_forward if forward else tab.page.go_back)()
    tab.snap(name, 3500)
    note_document(tab)


def round_trips(tab: Tab) -> None:
    """세 번 나갔다 와서 한 바퀴씩 만지고, 뒤로 · 앞으로 간다. 단추 하나에 일이 두 번 되지 않는지가 여기서 드러난다."""
    mark_document(tab)
    for n in range(3):
        follow(tab, PAGE)
        tab.snap(f"들어옴 {n}", 0)
        note_document(tab)
        handle(tab)
        leave(tab)
        tab.page.keyboard.press("Escape")
        note_document(tab)
    go_back(tab, "뒤로")
    tab.click(tab_button("summary"))
    handle(tab)
    tab.page.go_back()
    tab.page.wait_for_timeout(3500)
    note_document(tab)
    tab.forget()
    go_back(tab, "앞으로", forward=True)


def summary_trips_by_shell(tab: Tab) -> None:
    tab.new_page(AWAY)
    let_shell_swap(tab)
    round_trips(tab)


def summary_trips_by_link(tab: Tab) -> None:
    tab.new_page(AWAY)
    round_trips(tab)


def summary_back_through_shell(tab: Tab) -> None:
    """셸이 본문만 갈아 끼운 화면에서 뒤로 · 앞으로를 되풀이한다."""
    tab.new_page(AWAY)
    mark_document(tab)
    let_shell_swap(tab)
    follow(tab, PAGE)
    tab.click(tab_button("products"))
    leave(tab)
    for n in range(2):
        go_back(tab, f"뒤로 {n}")
        tab.click(tab_button("summary"))
        handle(tab)
        tab.click(tab_button("products"))
        tab.page.evaluate("localStorage.clear()")
        go_back(tab, f"앞으로 {n}", forward=True)


def summary_back_by_full_load(tab: Tab) -> None:
    """화면을 통째로 다시 읽는 길에서 뒤로 온다."""
    tab.go(PAGE)
    mark_document(tab)
    tab.click(tab_button("products"))
    leave(tab)
    go_back(tab, "뒤로")
    tab.note("제목", tab.page.title())
    tab.reload()
    tab.new_page(PAGE)
    tab.click(tab_button("ops"))
    tab.page.goto(tab.base + AWAY, wait_until="load")
    tab.page.wait_for_timeout(1300)
    tab.forget()
    go_back(tab, "주소로 떠났다가 뒤로")
    tab.click(tab_button("summary"))
    handle(tab)
    go_back(tab, "앞으로", forward=True)


def summary_tooltips(tab: Tab) -> None:
    for name in ("summary", "analytics"):
        tab.new_page(f"{PAGE}?tab={name}")
        for target in (preset("last_3_months"), '[data-settlement-granularity="month"]'):
            tab.click(target)
            tab.note("풍선말", *tab.page.evaluate(TOOLTIPS))
        tab.resize(900, 800, "좁은 창")


def summary_broken_answers(tab: Tab) -> None:
    for name, status, body in BROKEN:
        tab.new_page(f"{PAGE}?tab=analytics", lambda opened: opened.answer(SUMS, status, body))
        tab.snap(f"답 {name}", 0)
        tab.real_answer(SUMS)
        if tab.visible("[data-settlement-retry]").count():
            tab.click("[data-settlement-retry]", name=f"다시 시도 {name}")


def summary_dates(tab: Tab) -> None:
    """날짜를 직접 넣어 본다. 거꾸로 된 기간 · 몇 해 치 · 빈 칸도 넣는다. 끝에는 먼저 물은 답이 나중에 온다."""
    tab.go(PAGE)
    for first, last in (("2026-10-01", "2026-10-31"), ("2026-10-31", "2026-10-01"), ("2020-01-01", "2026-12-31"), ("", "2026-12-31")):
        type_dates(tab, first, last)
    delay_answers(tab, "settlement/aggregates", 1500)
    tab.press(preset("last_month"), ms=30)
    tab.click(preset("this_year"), name="먼저 물은 답이 늦게 옴", ms=2500)


SCENES = (
    summary_open_by_address, summary_press_tabs, summary_tab_keys, summary_font_and_focus, summary_tooltips, summary_broken_answers,
    summary_dates, summary_trips_by_shell, summary_trips_by_link, summary_back_through_shell, summary_back_by_full_load)
