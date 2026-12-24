"""완료 화면에서 하는 일들. 완료 구역의 옛 코드를 지울 때 `completion*.py` 네 파일을 함께 지운다.

    python -X utf8 tools/qa/same_actions.py completion --data completion …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave import completion_answers, completion_shell, completion_windows
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/completion"
LOOK = Look(page=PAGE, screen=Screen(
    whole=(".erp-completion", ".foms-cmp-viewer", ".foms-cmp-sheet", "#erp-settlement-modal"),
    texts=(".erp-completion", ".foms-cmp-viewer"), history=True))
QUEUE = "[data-cmp-queue] [data-cmp-pick]"
AS_ROWS = "[data-cmp-asbox] [data-cmp-pick]"
AS_MORE = "[data-cmp-asmore]:not(:disabled)"


def pick_day(tab: Tab, box: str, day: str) -> None:
    """날짜 칸의 값을 바꾼다. 브라우저의 달력 창은 눌러 볼 수 없어 값이 바뀐 신호를 직접 준다."""
    tab.page.locator(box).first.evaluate("(box, day) => { box.value = day; box.dispatchEvent(new Event('change', {bubbles: true})); }", day)
    tab.snap(f"날짜 {day}", 1100)


def pc_search(tab: Tab) -> None:
    tab.go(PAGE)
    box = tab.page.locator("[data-cmp-search]")
    for word in ("시험손님", "시험손님말일", "#513", "513", "ㅅㅎ", "말일", " 손님 ", "없는이름", "<b>", ""):
        box.fill(word)
        tab.snap(f"찾기 {word!r}")
    box.press_sequentially("많은손", delay=20)
    tab.snap("한 글자씩")
    tab.click(QUEUE, 3)
    tab.click(QUEUE, 12)


def pc_dates(tab: Tab) -> None:
    tab.go(PAGE)
    for day in ("2026-12-11", "2026-12-16", "2026-10-05", "2026-11-20", "2025-01-02", "2027-01-01", "", "2026-12-14"):
        pick_day(tab, "[data-cmp-desk-day-pick]", day)
    for nth in range(tab.page.locator("[data-cmp-desk-day]").count()):
        tab.click("[data-cmp-desk-day]", nth)
    tab.click(".foms-cmp-day.is-cal")


def pc_as(tab: Tab) -> None:
    tab.go(PAGE)
    for kind in ("set", "remake", "all"):
        tab.click(f'[data-cmp-asfilter="{kind}"]')
        tab.click_each(AS_ROWS, 40)
    for _ in range(4):
        if not tab.page.locator(AS_MORE).count():
            break
        tab.click("[data-cmp-asmore]")
    tab.page.evaluate("document.querySelectorAll('.foms-cmp-scroll').forEach(box => { box.scrollTop = 300; })")
    tab.click(AS_ROWS, 7)
    tab.click(AS_ROWS, 9)


def pc_queue(tab: Tab) -> None:
    tab.go(PAGE)
    for day in ("all", "2026-12-11", "2026-12-12", "2026-12-10"):
        tab.click(f'[data-cmp-desk-day="{day}"]')
        tab.click_each(QUEUE, 45)


def people_picks(tab: Tab) -> None:
    """기사와 담당을 바꿔 본다."""
    tab.go(PAGE)
    boxes = "[data-cmp-worker]", "[data-cmp-manager]"
    for box in boxes:
        values = tab.visible(box).first.evaluate("box => [...box.options].map(option => option.value)")
        for value in [*values[1:5], ""]:
            tab.pick(box, value, ms=1100)
    worker, manager = (tab.visible(box).first for box in boxes)
    worker.select_option(index=1)
    tab.page.wait_for_timeout(1200)
    manager.select_option(index=1)
    tab.snap("둘 다", 1200)


def many(tab: Tab) -> None:
    """주문을 여섯 배로 늘려 '더 보기'가 여러 번 눌리게 한다."""
    tab.edit_answer(completion_answers.API, completion_answers.six_times)
    tab.go(PAGE)
    for kind in ("", "wait", "set", "remake", "all"):
        if kind and not tab.click(f'[data-cmp-asfilter="{kind}"]'):
            continue
        for _ in range(4):
            if not tab.visible(AS_MORE).count():
                break
            tab.click("[data-cmp-asmore]")
        tab.click(AS_ROWS, 24)
    tab.page.evaluate("document.querySelectorAll('.foms-cmp-scroll').forEach(box => { box.scrollTop = 500; })")
    tab.snap("굴림")
    tab.click(AS_ROWS, 26)
    tab.click(QUEUE, 12)


def alerts(tab: Tab) -> None:
    """알림이나 다른 화면이 여는 주소."""
    for query in ("focus_order=513", "focus_order=513&from_alert=1&mine=1", "focus_order=552&mine=1", "q=513&focus_order=552",
                  "focus_order=999999", "search=%EB%A7%90%EC%9D%BC&mine=1", "focus_order=520&from_alert=1", "mine=1"):
        tab.go(f"{PAGE}?{query}", f"주소 {query}")


def press_tabs(tab: Tab, keys: tuple[str, ...]) -> None:
    """이 계정에 있는 탭만 차례로 누른다."""
    for key in keys:
        if tab.page.locator(f"[data-tab={key}]").count():
            tab.click(f"[data-tab={key}]")


def phone_tabs(tab: Tab) -> None:
    tab.go(PAGE)
    press_tabs(tab, ("as", "remake", "done", "week", "today"))
    tab.click("[data-tab=done]")
    tab.click("[data-cmp-more]", ms=1500)
    press_tabs(tab, ("as", "remake", "week", "today", "done"))


def phone_boss(tab: Tab) -> None:
    tab.go(PAGE)
    for day in ("2026-12-11", "2026-10-05", "2025-01-02", ""):
        pick_day(tab, "[data-cmp-day-pick]", day)
    for nth in range(tab.page.locator("[data-cmp-day]").count()):
        tab.click("[data-cmp-day]", nth)


STAFF = ("sales", "installer", "as_installer")
RUNS = [
    *(Run("admin", "pc", act) for act in (
        pc_search, pc_dates, pc_as, pc_queue, people_picks, completion_windows.pc_viewer, completion_windows.pc_visit_viewer,
        completion_windows.money, many, completion_shell.pc_shell, alerts, completion_answers.broken, completion_answers.nasty)),
    *(Run("admin", "phone", act) for act in (
        phone_boss, people_picks, completion_windows.phone_viewer, alerts, completion_answers.broken, completion_answers.nasty,
        completion_shell.phone_shell)),
    *(Run(who, "phone", act) for who in STAFF for act in (
        phone_tabs, completion_windows.phone_viewer, completion_answers.nasty, alerts, completion_shell.phone_shell)),
    Run("installer", "tablet", completion_windows.pc_viewer),
    Run("sales", "tablet", completion_shell.pc_shell),
    Run("installer", "phone", completion_windows.field_upload),
    Run("admin", "pc", completion_windows.pc_as_sheet),
    Run("sales", "phone", completion_windows.phone_as_sheet),
    Run("admin", "phone", completion_windows.phone_boss_photos),
    Run("sales", "phone", completion_windows.phone_week_photos),
    Run("installer", "phone", completion_windows.phone_photos),
    Run("as_installer", "phone", completion_windows.phone_photos),
]
