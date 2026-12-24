"""완료 화면: 다른 화면에 갔다 왔을 때. 셸은 화면을 통째로 새로 읽지 않고 본문만 바꾼다. 묶음은 `completion.py` 의 RUNS 가 부른다.

완료 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from typing import Callable

from tools.qa.behave.completion_windows import send_through_shell
from tools.qa.behave.tab import Tab

PAGE = "/erp/completion"
AWAY = "/erp/construction/dashboard"
WORKER = "[data-cmp-worker]"
OPEN_MONEY = '[data-action="open-settlement-modal"]'


def hop(tab: Tab, to: str) -> None:
    """셸로 화면을 옮긴다."""
    tab.page.wait_for_function("() => window.FOMS_ERP_SHELL && window.FOMS_ERP_SHELL.navigateByShell", timeout=60_000)
    tab.page.evaluate("to => { window.FOMS_ERP_SHELL.navigateByShell(to); }", to)
    tab.page.wait_for_function("here => !!document.querySelector('.erp-completion') === here", arg=to == PAGE, timeout=60_000)
    tab.page.wait_for_timeout(2500)


def round_trips(tab: Tab, work: Callable[[Tab], None], open_day: Callable[[Tab], None], opener: str) -> None:
    """세 번 나갔다 온 뒤 `work` 를 하고, 사진을 연 채 떠났다가 돌아온다.

    두 번째부터는 앞의 스크립트가 남아 있을 수 있어, 단추 하나에 일이 두 번 되지 않는지가 여기서 드러난다.
    """
    tab.go(PAGE)
    tab.page.evaluate("window.__same = 1")
    for n in range(3):
        hop(tab, AWAY)
        tab.forget()
        hop(tab, PAGE)
        tab.note("셸로 바꿈", tab.page.evaluate("window.__same === 1"))
        tab.snap(f"돌아옴 {n}", 800)
    work(tab)
    open_day(tab)
    if tab.click(opener):
        tab.click('[data-viewer-step="1"]')
        tab.key("ArrowRight")
        tab.back()
        tab.click(opener)
        tab.click("[data-viewer-close]", ms=1100)
    tab.click(opener)
    hop(tab, AWAY)
    tab.snap("창을 연 채 떠남")
    tab.back()
    tab.snap("돌아온 뒤 한참", 4000)


def desk_work(tab: Tab) -> None:
    """거르기 · 기사 고르기 · 창 크기 · 정산 창."""
    tab.click('[data-cmp-asfilter="set"]')
    tab.pick(WORKER, 1, "기사", 1200)
    tab.pick(WORKER, "", "기사 되돌림", 1200)
    tab.resize(1500, 1300, "창 크기")
    tab.resize(1500, 500, "낮은 창")
    tab.click(OPEN_MONEY, ms=1000)
    tab.pick("#erp-settlement-department", "SALES", "귀속", 700)
    tab.click("#erp-settlement-submit")
    tab.click("#erp-settlement-modal [data-bs-dismiss]", ms=1000)
    tab.page.set_viewport_size({"width": 1500, "height": 1300})
    tab.page.wait_for_timeout(300)


def phone_work(tab: Tab) -> None:
    """지난 것 더 보기 · AS 접수."""
    tab.click("[data-tab=done]")
    tab.click("[data-cmp-more]", ms=1300)
    tab.click("[data-tab=today], [data-tab=week]")
    if tab.click("[data-cmp-as]"):
        tab.page.locator(".foms-cmp-sheet textarea").fill("한 번만")
        send_through_shell(tab, "한 번만 접수", 2500)


def open_week(tab: Tab) -> None:
    tab.click("[data-tab=week]" if tab.page.locator("[data-tab=week]").count() else '[data-cmp-day="2026-12-11"]')


def pc_shell(tab: Tab) -> None:
    round_trips(tab, desk_work, lambda t: t.click('[data-cmp-desk-day="2026-12-11"]'), "[data-cmp-detail] [data-cmp-view]:not(:disabled)")


def phone_shell(tab: Tab) -> None:
    round_trips(tab, phone_work, open_week, "[data-cmp-view]:not(:disabled)")
