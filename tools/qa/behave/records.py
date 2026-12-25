"""기록 보기 네 화면에서 하는 일들. 이 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py records --data records …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import json

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/security_logs"
FILES, CHANGES, REASONS = "/admin/file-access-logs", "/change-logs", "/admin/change-reasons"
BOX = ".container.mt-4, .container-fluid.mt-4"
LOOK = Look(page=PAGE, screen=Screen(whole=(BOX, "#revertModal"), texts=(BOX, "#revertModal"), history=True))
SUBMIT, REVERT, CONFIRM = 'form.row button[type="submit"]', ".btn-outline-warning", "#btn-confirm-revert"
MY_CHANGES, COMPENSATE, STATS = "**/api/me/change-events*", "**/compensate", "**/api/orders/change-reason-stats*"
NASTY = '<img src=x onerror="alert(1)">'
WIDTHS = "() => [...document.querySelectorAll('thead th')].map(th => Math.round(th.getBoundingClientRect().width))"
KEPT = "() => Object.keys(localStorage).filter(key => key.includes('auditTable')).sort().map(key => `${key} ${localStorage[key]}`)"


def send(tab: Tab, **values: str) -> None:
    """거르는 칸을 채우고 '필터 적용'을 누른다."""
    for name, value in values.items():
        tab.page.locator(f"#{name}").fill(value)
    tab.click(SUBMIT, name=f"거르기 {values}", ms=1300)


def filters(tab: Tab) -> None:
    tab.go(PAGE)
    send(tab, action="ORDER_STRUCTURED_SAVED", target_type="order")
    send(tab, action="", target_type="", search="자정")
    send(tab, search="", changed_field="schedule.measurement.date", changed_value="2026-12-20")
    send(tab, changed_field="", changed_value="", date_from="2026-12-16", date_to="2026-12-16")
    tab.page.locator("#include_denied").evaluate("box => box.click()")
    tab.pick("#user_id", "")
    send(tab)
    tab.click("form.row a.btn-secondary", name="초기화", ms=1300)
    tab.go(FILES)
    tab.pick("#action", "FILE_PRESIGNED")
    send(tab, storage_key="orders/2/")
    tab.page.locator("#include_legacy").evaluate("box => box.click()")
    send(tab, storage_key="", order_id="1")
    tab.click("form.row a.btn-secondary", name="초기화", ms=1300)


def folds(tab: Tab) -> None:
    tab.go(f"{PAGE}?date_from=2026-12-16&date_to=2026-12-16")
    tab.click_each("details > summary", 20)
    tab.click_each("details > summary", 6)


def pages(tab: Tab) -> None:
    for path in (f"{PAGE}?search=로그인&date_from=2026-12-01", f"{FILES}?include_legacy=1"):
        tab.go(path)
        tab.click(".pagination a", 1, name="다음", ms=1300)
        tab.click(".pagination a", 0, name="이전", ms=1300)
        tab.back()
        tab.forward()


def widths(tab: Tab) -> None:
    """칸 사이를 끌어 폭을 바꾸고, 새로고침한 뒤와 좁은 창에서도 본다."""
    for path in (PAGE, FILES):
        tab.go(path)
        tab.note("폭", tab.page.evaluate(WIDTHS))
        edge = tab.page.locator("thead th").nth(1).bounding_box()
        x, y = edge["x"] + edge["width"], edge["y"] + edge["height"] / 2
        tab.page.mouse.move(x, y)
        tab.page.mouse.down()
        tab.page.mouse.move(x + 60, y, steps=6)
        tab.page.mouse.up()
        tab.snap("끌어서 넓힘")
        tab.note("폭", tab.page.evaluate(WIDTHS))
        tab.note("남긴 것", tab.page.evaluate(KEPT))
        tab.reload()
        tab.note("폭", tab.page.evaluate(WIDTHS))
    for kept in ("깨진 글", "[1,2]", "[10,200,200,200,200,200,200]"):
        tab.page.evaluate("kept => localStorage.setItem('foms.auditTable.columnWidths.file-access-logs', kept)", kept)
        tab.reload(f"남긴 값이 {kept}")
        tab.note("폭", tab.page.evaluate(WIDTHS))
    tab.resize(800, 900, "좁은 창")
    tab.reload("좁은 창에서 새로고침")
    tab.resize(1400, 900, "다시 넓은 창")
    tab.note("폭", tab.page.evaluate(WIDTHS))


def locked(tab: Tab) -> None:
    """관리자가 아니면 세 화면이 열리지 않는다."""
    for path in (PAGE, FILES, REASONS, CHANGES):
        tab.go(path, path)


def my_changes(tab: Tab) -> None:
    tab.go(CHANGES)
    tab.click("#btn-refresh-events", name="새로고침 단추")
    if not tab.visible(REVERT).count():
        return
    for nth in (0, 1):
        tab.click(REVERT, nth)
        tab.page.locator("#revert-reason").fill("쓰다 만 글")
        tab.click("#revertModal .btn-secondary", name="취소")
    tab.click(REVERT)
    tab.click(CONFIRM, name="사유 없이 실행")


def revert(tab: Tab) -> None:
    """되돌릴 수 있는 것과 없는 것을 모두 해 본다."""
    tab.go(CHANGES)
    for nth in range(tab.visible(REVERT).count()):
        tab.click(REVERT, nth)
        tab.page.locator("#revert-reason").fill(f"  잘못 고름 {nth}  ")
        tab.click(CONFIRM, name=f"실행 {nth}", ms=1500)
        if tab.visible("#revertModal").count():
            tab.click("#revertModal .btn-secondary", name="닫기")


def revert_troubles(tab: Tab) -> None:
    """되돌리기에 서버가 이상하게 답할 때."""
    tab.go(CHANGES)
    tab.click(REVERT)
    tab.page.locator("#revert-reason").fill("사유")
    for status, body in ((500, "{}"), (400, json.dumps({"success": False, "message": NASTY})), (500, "글"), (200, "null"), (0, "")):
        tab.answer(COMPENSATE, status, body)
        tab.click(CONFIRM, name=f"답 {status} {body}")
        tab.real_answer(COMPENSATE)


def list_troubles(tab: Tab) -> None:
    """목록에 서버가 이상하게 답할 때."""
    odd = {"id": 1, "order_id": "1/2?가", "customer_name": NASTY, "what_label": NASTY, "how_text": NASTY, "reason": NASTY,
           "when": NASTY, "event_type": "X", "is_override": True}
    bare = {"id": 2, "order_id": None, "event_type": None}
    tab.go(CHANGES)
    for status, body in ((500, "{}"), (500, json.dumps({"success": False, "message": NASTY})), (200, "글"), (200, "null"), (0, ""),
                         (200, json.dumps({"success": True, "events": [], "total": 0})), (200, json.dumps({"success": True})),
                         (200, json.dumps({"success": True, "events": [odd, bare], "total": 9}))):
        tab.answer(MY_CHANGES, status, body)
        tab.click("#btn-refresh-events", name=f"답 {status} {body}")
        tab.real_answer(MY_CHANGES)


def reasons(tab: Tab) -> None:
    tab.go(REASONS)
    for days in ("7", "90", "30"):
        tab.pick('[data-role="days"]', days)


def reason_troubles(tab: Tab) -> None:
    tab.go(REASONS)
    good = {"required": 0, "attached": 0, "skipped": 0, "by_code": [{"label": NASTY, "count": 1}]}
    for nth, (status, body) in enumerate((
            (500, json.dumps({"success": False, "error": NASTY})), (500, "{}"), (200, "글"), (200, "null"), (0, ""),
            (200, json.dumps({"success": True})), (200, json.dumps({"success": True, "data": good})))):
        tab.answer(STATS, status, body)
        tab.pick('[data-role="days"]', ("7", "90")[nth % 2], name=f"답 {status} {body}")
        tab.real_answer(STATS)


def leave(tab: Tab) -> None:
    """네 화면을 차례로 다녀오고, 앞뒤로 오간다."""
    for path in (CHANGES, REASONS, PAGE, FILES):
        tab.go(path, path)
    tab.back()
    tab.back()
    tab.back()
    tab.forward()


RUNS = [
    *(Run("admin", size, act) for size in ("pc", "phone") for act in (filters, folds, pages, my_changes, revert_troubles, list_troubles,
                                                                       reasons, reason_troubles)),
    Run("admin", "tablet", filters), Run("admin", "pc", widths), Run("admin", "tablet", widths), Run("admin", "pc", leave),
    Run("sales", "pc", my_changes), Run("sales", "phone", my_changes),
    *(Run(who, "pc", locked) for who in ("cs_manager", "sales")),
    Run("sales", "pc", revert), Run("admin", "phone", revert)]
