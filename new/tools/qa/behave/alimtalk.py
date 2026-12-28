"""주문 화면의 알림톡 창과 못 보낸 알림톡 화면에서 하는 일들. 알림톡의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py alimtalk --data alerts …      부르는 법은 same_actions.py 맨 위

견주기 서버는 바깥 연결을 막아 두어 실제로 나가는 알림톡은 없다. 보내려던 것은 장부에 적힌다.
"""
from __future__ import annotations

import json

from tools.qa.behave.notice_tab import close_notices, close_urgent, still
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

FAILURES = "/admin/alimtalk-failures?days=90"
LOOK = Look(page=FAILURES, screen=Screen(
    whole=("#erpAlimtalkModal", "#erpAlimtalkPickerModal", "#erpAlimtalkTraceModal", "[data-erp-alimtalk-trace]", ".erp-alimtalk-status"),
    texts=("body",), unseen=("class", "style"), styled=True, history=True), quiet=("favicon",))
MENU = "#erp-alimtalk-menu > button"
OPEN = "#erp-alimtalk-send-btn"
CONFIRM = "#erp-alimtalk-confirm-btn"
FOLD = "[data-erp-action-fold-toggle]"
SENT = "[data-erp-send-trace-toggle]"
TRACE_MARK = "[data-erp-alimtalk-trace-open]"
PICKER = "#erp-alimtalk-picker-btn"
CANCEL = "[data-erp-alimtalk-cancel]"
TRACE = "[data-erp-alimtalk-trace-open]:visible, [data-erp-alimtalk-trace] button:visible"
FAILED = json.dumps({"success": False, "error": "not_configured"}, ensure_ascii=False)


def _order(tab: Tab, order_id: int) -> None:
    still(tab)
    tab.page.goto(f"{tab.base}/edit/{order_id}?open=erp-order", wait_until="load")
    tab.snap(f"주문 {order_id}", 6000, merge="/attachments")
    close_urgent(tab)
    close_notices(tab)


def _unfold(tab: Tab, target: str, fold: str) -> None:
    """단추가 접힌 묶음 안에 있으면 먼저 펼친다."""
    if not tab.page.locator(f"{target}:visible").count() and tab.page.locator(fold).count():
        tab.click(fold, name="단추 펼치기", ms=700)


def _trace(tab: Tab, name: str) -> None:
    """보낸 이력 창을 연다. 휴대폰은 보낸 기록 한 줄을 펼쳐야 단추가 나온다."""
    for fold in (FOLD, SENT):
        _unfold(tab, SENT if fold == FOLD else TRACE_MARK, f"{fold}:visible")
    tab.click(TRACE, name=name, ms=1500)


def _ask(tab: Tab, size: str) -> None:
    """보내기 창을 연다. PC 는 메뉴에서, 휴대폰은 고르기 창에서 누른다."""
    if size == "phone":
        _unfold(tab, PICKER, f"{FOLD}:visible")
        tab.click(PICKER, name="고르기 창", ms=900)
        tab.click("#erp-alimtalk-send-btn-sheet", name="예약 내역", ms=2000)
        return
    tab.click(MENU, name="알림톡 메뉴", ms=500)
    tab.click(OPEN, name="예약 내역", ms=2000)


def _send(tab: Tab, size: str) -> None:
    """미리 본 뒤 취소하고, 다시 열어 보낸다. 보낸 표시와 이력을 본다."""
    _order(tab, 1)
    _ask(tab, size)
    tab.click(CANCEL, name="취소", ms=900)
    _ask(tab, size)
    tab.click(CONFIRM, name="보내기", ms=2500)
    _trace(tab, "이력")


def _refused(tab: Tab, size: str) -> None:
    """보내지 못한 까닭이 창에 남는다."""
    _order(tab, 2)
    _ask(tab, size)
    tab.answer("**/api/kakao/alimtalk/send-manual/*", 400, FAILED)
    tab.click(CONFIRM, name="거절됨", ms=1500)


def _closed(tab: Tab, size: str) -> None:
    """전화가 없거나 실측일이 없는 주문은 보내기가 막힌다."""
    for order_id in (5, 7):
        _order(tab, order_id)
        _ask(tab, size)


def _history(tab: Tab, size: str) -> None:
    for order_id in (3, 4):
        _order(tab, order_id)
        _trace(tab, f"주문 {order_id} 이력")


def send_pc(tab: Tab) -> None:
    _send(tab, "pc")


def send_phone(tab: Tab) -> None:
    _send(tab, "phone")


def refused_pc(tab: Tab) -> None:
    _refused(tab, "pc")


def refused_phone(tab: Tab) -> None:
    _refused(tab, "phone")


def closed_pc(tab: Tab) -> None:
    _closed(tab, "pc")


def closed_phone(tab: Tab) -> None:
    _closed(tab, "phone")


def history_pc(tab: Tab) -> None:
    _history(tab, "pc")


def history_phone(tab: Tab) -> None:
    _history(tab, "phone")


def failures(tab: Tab) -> None:
    """기간과 종류로 거르고, 다음 쪽과 주문으로 갔다 온다."""
    tab.go(FAILURES)
    tab.click(".page-item:not(.disabled):not(.active) .page-link", 0, name="다음 쪽", ms=1500)
    tab.pick("#kind", 1)
    tab.page.locator("#days").fill("30")
    tab.click('form button[type="submit"]:visible', name="거르기", ms=1500)
    tab.back()
    tab.click('table a[href*="/edit/"]', 0, name="주문 열기", ms=3500)


RUNS = [
    *(Run("sales", "pc", act) for act in (closed_pc, history_pc, refused_pc, send_pc)),
    *(Run("sales", "phone", act) for act in (closed_phone, history_phone, refused_phone, send_phone)),
    *(Run("admin", size, failures) for size in ("pc", "phone")),
]
