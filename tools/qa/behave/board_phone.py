"""현황판 휴대폰 화면에서 하는 일들. 현황판 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py board_phone --data board …      부르는 법은 same_actions.py 맨 위

거르지 않고 열면 홈(달력 · 오늘 · 위험)이, 거르면 주문 줄 목록이 나온다. PC 와 태블릿은 `board.py` 에 있다.
"""
from __future__ import annotations

from tools.qa.behave.board_steps import leave_and_return, patient, tap
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/dashboard"
BODY = (".erp-dashboard-orders", ".offcanvas")
LOOK = Look(page=PAGE, screen=Screen(whole=BODY, texts=BODY, history=True, storage="erp[-_.]",
                                    unseen=("class", "style", "hidden"), styled=True),
            quiet=("/api/notices", "notif", "favicon"))
MONTH, DAY_SHEET, COLORS = ".foms-tower__cal-arrow", "[data-foms-day-ops]", "[data-foms-colors-sheet]"
CARD = ".foms-queue-card-v2"
SAVE = ".foms-tower__colors-save"


def day(iso: str) -> str:
    return f'.foms-tower__cal-cell[data-iso="{iso}"]'


@patient
def calendar(tab: Tab) -> None:
    """달을 넘긴다. 못 받으면 어떻게 되는지도 본다."""
    tab.go(PAGE)
    for nth in (1, 1, 0, 0, 0):
        tab.click(MONTH, nth)
    tab.click(".foms-tower__cal-thismonth")
    address = "**/erp/dashboard/field-calendar**"
    for status, body in ((500, "고장"), (200, "")):
        tab.answer(address, status, body, "text/html")
        tab.click(MONTH, 1, name=f"달력 답 {status}")
    tab.real_answer(address)
    tab.click(MONTH, 1)
    tab.reload()


@patient
def day_list(tab: Tab) -> None:
    """날짜를 눌러 그날 목록을 보고, 종류를 바꾸고, 앞뒤 날로 넘긴다."""
    tab.go(PAGE)
    for iso in ("2026-12-16", "2026-12-22", "2026-12-27", "2026-12-23"):
        tab.click(day(iso))
        for kind in ("construction", "measure", "as", "all"):
            tab.click(f'[data-foms-day-tab="{kind}"]')
        tab.key("Escape")
    tab.click(".foms-tower__today-btn")
    for step in ("1", "1", "-1", "-1", "-1"):
        tab.click(f'[data-foms-day-step="{step}"]')
    tab.click(f"{DAY_SHEET} .foms-tower__sheet-icon[data-foms-sheet-close]")
    tab.click(day("2026-12-21"))
    tab.click(f"{DAY_SHEET} [data-foms-day-ops-list] a", 0)
    tab.back()
    tab.click(day("2026-12-31"))
    tab.click('[data-foms-day-step="1"]', name="해가 바뀌는 날")
    tab.click('[data-foms-day-tab="measure"]')
    tab.click("[data-foms-day-queue]")


@patient
def day_refused(tab: Tab) -> None:
    address = "**/erp/dashboard/field-ops**"
    tab.go(PAGE)
    for status, body in ((500, "고장"), (403, "막힘"), (200, "")):
        tab.answer(address, status, body, "text/html")
        tab.click(day("2026-12-17"), name=f"그날 목록 답 {status} {body!r}")
        tab.key("Escape")
    tab.real_answer(address)
    tab.click(day("2026-12-17"))


def _write_colors(tab: Tab, yellow: str, pink: str) -> None:
    """저장하면 셸이 주소도 옮겨 창이 닫힌다(옛 코드도 그렇다). 닫혀 있으면 다시 연다."""
    if not tab.visible(f"{COLORS} [name=yellow_from]").count():
        tab.click("[data-foms-colors-open]", name="색 기준 열기")
    tab.page.locator(f"{COLORS} [name=yellow_from]").fill(yellow)
    tab.page.locator(f"{COLORS} [name=pink_from]").fill(pink)
    tab.click(SAVE, name=f"칸 색 저장 {yellow!r} {pink!r}")


@patient
def colors(tab: Tab) -> None:
    """칸 색 기준을 틀리게도 맞게도 저장한다. 다른 창이 먼저 저장했을 때와 고장일 때도 본다."""
    tab.go(PAGE)
    tab.click("[data-foms-colors-open]")
    for yellow, pink in (("", "3000"), ("3000", "3000"), ("글", "3000"), ("2000", "2600")):
        _write_colors(tab, yellow, pink)
    tab.click("[data-foms-colors-open]", name="저장한 값이 남음")
    tab.page.evaluate("""async () => {
        const token = document.querySelector('meta[name="csrf-token"]')?.content || '';
        const now = await (await fetch('/erp/dashboard/calendar-colors')).json();
        await fetch('/erp/dashboard/calendar-colors', {method: 'POST', headers: {'Content-Type': 'application/json',
            'X-CSRFToken': token}, body: JSON.stringify({enabled: true, yellow_from: 1000, pink_from: 5000,
            settings_version: now.data.version})});
    }""")
    _write_colors(tab, "2100", "2700")
    tab.click("[data-foms-colors-open]", name="끄려고 다시 열기")
    tab.click(f"{COLORS} [name=enabled]")
    tab.click(SAVE, name="칸 색을 끄고 저장")
    tab.answer("**/erp/dashboard/calendar-colors", 500, "고장", "text/html")
    tab.click("[data-foms-colors-open]", name="기준을 못 받음")
    _write_colors(tab, "2100", "2700")
    tab.click(f"{COLORS} .foms-tower__sheet-backdrop")
    tab.real_answer("**/erp/dashboard/calendar-colors")


@patient
def home_links(tab: Tab) -> None:
    """홈의 카드와 단계, 쓰다 만 주문. 눌러 나갔다가 돌아온다."""
    tab.go(PAGE)
    if tab.visible("#foms-draft-resume-bar").count():
        for target in ("#foms-draft-resume-bar", ".foms-draft-resume__delete", "#foms-draft-resume-bar"):
            tab.click(target)
    for target, most in ((".foms-tower__risk", 5), (".foms-tower__quick-card", 2), (".foms-tower__stage", 3)):
        for nth in range(min(most, tab.page.locator(target).count())):
            leave_and_return(tab, target, nth)
    leave_and_return(tab, ".foms-tower__all-queue")
    leave_and_return(tab, ".foms-shell-fab")


@patient
def queue(tab: Tab) -> None:
    """줄 목록을 끝까지 이어 받고, 칩으로 거르고, 카드를 연다."""
    tab.go(f"{PAGE}?view=queue")
    more = tab.page.locator("[data-foms-mobile-queue-sentinel]")
    if more.count():  # 주문이 한 쪽에 다 들어가면 없다.
        more.evaluate("more => more.scrollIntoView()")
        tab.snap("끝까지 내림")
    tab.reload()
    for nth in (1, 2, 0):
        tab.click(".foms-v2h-chip", nth)
    tab.click("[data-foms-lastcall-filter]")
    tab.click("[data-foms-lastcall-filter]")
    tab.go(f"{PAGE}?view=queue&stage=DRAWING&sort=schedule")
    tap(tab, "[data-foms-mobile-filter-open]")
    leave_and_return(tab, f"{CARD} a[href^='/']", 0)
    tab.go(f"{PAGE}?q=%EC%97%86%EB%8A%94%EB%A7%90", "없는 말")
    tab.go(f"{PAGE}?view=queue&focus_order=158", "지난 주문을 짚음")


RUNS = [
    *(Run("admin", "phone", act) for act in (calendar, day_list, day_refused, colors, home_links, queue)),
    Run("sales", "phone", home_links), Run("sales", "phone", day_list), Run("viewer", "phone", calendar),
    Run("freelancer", "phone", queue),
]
