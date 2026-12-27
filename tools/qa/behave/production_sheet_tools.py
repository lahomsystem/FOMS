"""`production_sheet.py` 의 장면이 함께 쓰는 것: 무엇을 적을지, 화면을 여는 법, 다른 기기의 저장. 그 파일과 함께 지운다."""
from __future__ import annotations

import datetime
import functools
import json
import zlib
from typing import Any, Callable

from tools.qa.behave.tab import Look, Tab
from tools.qa.page_text import Screen

HOME, SHEET = "/erp/production/home", "/erp/production/sheet/"
SAVE = "**/api/orders/"
#: 화면 몸통과, 몸통 밖에 뜨는 창(사유 · 확인 · 불량 · 급한 알림 · 크게 보기).
WHOLE = ("[data-foms-prod-home], [data-foms-prod-sheet-page]", "[data-foms-reason-sheet]", "[data-foms-sheet-confirm]",
         "[data-foms-defect-report]", "#foms-urgent-alert", "#global-image-viewer")
#: 새 묶음이 저마다 뿌리에 남기는 '시작했음' 표시.
STARTED = tuple(f"data-started-{name}" for name in (
    "as-done", "board", "days", "defect-report", "defects", "edit", "flow", "home", "pc-sheet", "sheet", "sheet-date", "sheet-factory",
    "sheet-rework", "steps"))
LOOK = Look(page="/erp/production", rest=900, quiet=("/api/notices", "/favicon.ico", "notifications/badge", "notifications/pending", "notifications/push", "pending-count"),
            screen=Screen(whole=WHOLE, texts=WHOLE, unseen=("class", "style", "hidden", *STARTED), styled=True))

REFUSED = json.dumps({"success": False, "error": "저장하지 못했습니다"})
#: 저장마다 붙는 아무 번호를 정해진 차례로 내준다. 묶음마다 앞자리가 달라 서로 겹치지 않는다.
NUMBERS = """(() => {
    Math.random = () => 0.5;
    crypto.randomUUID = () => {
        const turn = Number(localStorage.getItem('qa-turn') || 0) + 1;
        localStorage.setItem('qa-turn', turn);
        return 'SEED-0000-4000-8000-' + String(turn).padStart(12, '0');
    };
})()"""


def steady(act: Callable[[Tab], None]) -> Callable[[Tab], None]:
    """돌릴 때마다 달라지는 것(아무 번호, 받는 때가 다른 알림 종의 수)을 붙들어 둔다."""
    @functools.wraps(act)
    def held(tab: Tab) -> None:
        width = tab.page.viewport_size["width"]
        tab.context.add_init_script(NUMBERS.replace("SEED", f"{zlib.crc32(f'{act.__name__} {width}'.encode()):08x}"))
        tab.context.route("**/erp/api/notifications/badge", lambda route: route.fulfill(json={"success": True, "count": 0}))
        act(tab)

    return held


def clear_alarms(tab: Tab) -> None:
    """남은 급한 알림을 미리 확인한다. 전체 화면 창이 떠 단추를 가리기 때문이다."""
    head = {"X-CSRF-Token": csrf(tab), "X-FOMS-Notification-Write": "1"}
    waiting = tab.context.request.get(f"{tab.base}/api/production/alarms/pending").json()["data"]
    for one in waiting["urgent"] + waiting["notices"]:
        tab.context.request.post(f"{tab.base}/erp/api/notifications/{one['notification_id']}/ack", headers=head)


def csrf(tab: Tab) -> str:
    return tab.page.evaluate("document.querySelector('meta[name=csrf-token]').content")


def open_home(tab: Tab) -> None:
    """첫 화면을 연다. 기기 표시(손가락으로 쓰는지)가 제대로 남을 때까지 다시 연다."""
    tab.new_page(HOME)
    kind = "coarse" if tab.page.viewport_size["width"] < 1300 else "fine"
    for _ in range(4):
        if f"foms_ptr={kind}" in tab.page.evaluate("document.cookie"):
            return
        tab.page.reload(wait_until="load")
        tab.page.wait_for_timeout(700)


def leave(tab: Tab) -> None:
    """앞 화면을 떠난다. 그 화면이 뒤늦게 보내는 요청이 다음 장면에 섞이지 않는다."""
    tab.page.goto("about:blank")
    tab.page.wait_for_timeout(300)
    tab.forget()


def on_floor(tab: Tab, address: str, name: str) -> None:
    """화면을 연다. 첫 화면을 먼저 열어 기기 표시를 남겨야 태블릿에서 저장 단추가 나온다."""
    open_home(tab)
    clear_alarms(tab)
    leave(tab)
    tab.go(address, name)


def on_sheet(tab: Tab, number: int) -> None:
    on_floor(tab, f"{SHEET}{number}", f"작업 시트 {number}")


def on_edit(tab: Tab, address: str, name: str) -> None:
    """PC 에서 [고치기]를 켜고 화면을 연다. 첫 화면은 두 번째 열 때부터 이 단추를 보인다."""
    open_home(tab)
    tab.page.reload(wait_until="load")
    tab.press('[data-foms-prod-edit="on"]', ms=2000)
    leave(tab)
    tab.go(address, name)


def pass_time(tab: Tab, seconds: int = 1) -> None:
    """멈춘 시계를 옮긴다. 창이 뜬 바로 뒤의 누름은 두 번 누름으로 보고 버리기 때문이다."""
    now = datetime.datetime.fromtimestamp(tab.page.evaluate("Date.now()") / 1000, datetime.timezone.utc)
    tab.page.clock.set_fixed_time(now + datetime.timedelta(seconds=seconds))


def answer_window(tab: Tab, button: str, name: str, ms: int = 1500) -> None:
    """막 뜬 창의 단추를 누른다."""
    pass_time(tab)
    tab.click(button, name=name, ms=ms)


def renew(tab: Tab, button: str, name: str) -> None:
    """화면을 새로 여는 단추를 누르고, 새 화면이 다 뜬 뒤에 적는다."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    pass_time(tab)
    tab.page.evaluate("window.qaBefore = true")
    if not tab.press(button, ms=300):
        return
    try:
        tab.page.wait_for_function("!window.qaBefore && document.readyState === 'complete'", timeout=20000)
    except PlaywrightTimeoutError:
        tab.note("새 화면이", "뜨지 않음")
    tab.snap(name, 1500)


def elsewhere(tab: Tab, path: str, body: dict[str, Any]) -> None:
    """같은 사람이 다른 기기에서 먼저 저장한다. 이 화면은 모른다."""
    answer = tab.context.request.post(tab.base + path, data=body, headers={"X-CSRF-Token": csrf(tab)})
    tab.note("다른 기기에서 저장", answer.status)
