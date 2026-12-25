"""출고 일정판: 바뀜 알림 · AS 메모와 차례 · 표의 글 칸 · 재시공 · 협력사 희망일. 묶음은 `ship_board.py` 의 RUNS 가 부른다."""
from __future__ import annotations

import re
from itertools import count
from typing import Any

from tools.qa.behave.ship_board_names import PAGE, UPDATE, refused_and_cut
from tools.qa.behave.tab import Tab

NOTE, NOTE_TEXT, NOTE_SAVE = "[data-as-note-open]", ".ship-as-modal__text", "[data-as-note-save]"
CHIP, POP_OK = "[data-prb-chip]", "[data-prb-pop-ok]"
CONFIRM = "**/partner-requests/*/confirm"
#: 희망일을 정한 뒤 되돌릴 수 있는 5초와, 저장한 뒤 화면을 새로 읽는 시간.
SENT, READ_AGAIN = 5800, 2600


def numbered_keys(tab: Tab) -> None:
    """저장할 때마다 붙는 겹침 막이 번호의 끝자리(아무 글)를 보낸 차례로 바꾼다. 그대로 두면 DB 에 남은 번호가 돌릴 때마다 다르다."""
    turn = count(1)

    def renumber(route: Any) -> None:
        headers = route.request.headers
        key = headers.get("idempotency-key")
        if key:
            headers = {**headers, "idempotency-key": re.sub(r"[^-]+$", f"{next(turn):08d}", key)}
        route.continue_(headers=headers)

    tab.page.route("**/api/**", renumber)


def pick_day(tab: Tab, box: str, day: str) -> None:
    """날짜 칸의 값을 바꾼다. 브라우저의 달력 창은 눌러 볼 수 없어 값이 바뀐 신호를 직접 준다."""
    tab.visible(box).first.evaluate("(box, day) => { box.value = day; box.dispatchEvent(new Event('change', {bubbles: true})); }", day)
    tab.snap(f"날짜 {day}")


def pc_ack(tab: Tab) -> None:
    """바뀜 알림을 확인한다. 거절당하면 그대로 남아야 한다."""
    button, api = ".js-shipment-change-ack", "**/shipment/change-ack"
    tab.go(PAGE)
    if tab.visible("[data-shipment-change-chip]").count():
        tab.click("[data-shipment-change-chip]")
    tab.answer(api, 500, '{"success":false,"message":"거절"}')
    tab.click(button, name="안 되는 확인", ms=1200)
    tab.real_answer(api)
    tab.click(button, ms=1800)
    tab.reload("확인이 남았는지")


def pc_note(tab: Tab) -> None:
    """AS 글: 닫기 · 지난 기록 붙이기 · 거절 · 끊김 · 저장. 이어서 AS 차례를 바꾼다."""
    numbered_keys(tab)
    tab.go(PAGE)
    if not tab.click(NOTE):
        return
    tab.click("button[data-as-note-close]")
    tab.click(NOTE)
    tab.key("Escape")
    if not tab.visible(NOTE_TEXT).count():
        tab.click(NOTE)
    if tab.visible("[data-as-note-pick], .ship-as-modal__pick").count():
        tab.click("[data-as-note-pick], .ship-as-modal__pick")
    tab.page.locator(NOTE_TEXT).fill("문이 <b>처집니다</b>\n둘째 줄 ")
    refused_and_cut(tab, lambda: tab.click(NOTE_SAVE, name="안 되는 저장", ms=1000))
    tab.click(NOTE_SAVE, ms=2500)
    for target in ('[data-as-seq-move="1"]', '[data-as-seq-move="-1"]', "[data-as-seq-fast]"):
        if tab.visible(target).count():
            tab.click(target, ms=2500)
    tab.reload("AS 글이 남았는지")


def pc_text(tab: Tab) -> None:
    """표의 글 칸: 고치기 · 그만두기 · 줄 더하기 · 빼기 · 거절."""
    row = "#shipment-row-6"
    view, box = f"{row} .shipment-text-row .shipment-text-view", f"{row} .shipment-text-input"
    tab.go(PAGE)
    if tab.click(view):
        tab.visible(box).first.fill("오전 9시 시험")
        tab.key("Tab", "고친 글", 1500)
    if tab.visible(view).count() and tab.click(view):
        tab.key("Escape", ms=1200)
        tab.key("Tab", "그대로 나감", 1200)
    # 더하기 단추는 칸의 빈 곳을 눌러야 나온다.
    for place, add, typed in ((".shipment-edit-list[data-field=drawing_managers]", ".btn-add-shipment-text-row", ".shipment-text-input"),
                              (".shipment-address-block", ".btn-add-site-extra", ".site-extra-input")):
        if tab.click(f"{row} {place}") and tab.click(f"{row} {add}"):
            tab.visible(f"{row} {place} {typed}").last.fill("시험 메모")
            tab.key("Tab", f"{add} 글", 1500)
    if tab.visible(f"{row} .btn-remove-shipment-text-row").count():
        tab.click(f"{row} .btn-remove-shipment-text-row", ms=1500)
    tab.answer(UPDATE, 403, '{"success":false,"message":"거절"}')
    if tab.visible(view).count() and tab.click(view):
        tab.visible(box).first.fill("안 될 글")
        tab.key("Tab", "안 되는 저장", 1500)
    tab.real_answer(UPDATE)
    tab.reload("글이 남았는지")


def pc_remake(tab: Tab) -> None:
    """다시 시공: 날짜 없이 저장 · 시공자 고르기 · 저장."""
    numbered_keys(tab)
    save, api = "[data-rmk-save]", "**/remake/visit"
    tab.go(PAGE)
    if not tab.visible("[data-rmk-row]").count():
        tab.note("다시 시공 줄 없음")
        return
    pick_day(tab, "[data-rmk-date]", "")
    tab.click(save, name="날짜 없이 저장")
    pick_day(tab, "[data-rmk-date]", "2026-12-22")
    tab.pick("[data-rmk-time]", 1)
    tab.click("[data-rmk-wk]")
    for nth in (0, 1):
        tab.click("[data-rmk-pill]", nth)
    tab.key("Escape")
    tab.answer(api, 400, '{"success":false,"message":"거절"}')
    tab.click(save, name="안 되는 저장", ms=1000)
    tab.real_answer(api)
    tab.click(save, ms=2500)


def wishes(tab: Tab) -> None:
    """희망일: 닫기 · 다른 날 칸 · 시간 · 되돌리기 · 거절 · 확정 · 확정 되돌리기."""
    tab.click(CHIP)
    tab.click("[data-prb-pop-close]")
    tab.click(CHIP)
    tab.key("Escape")
    tab.click(CHIP)
    tab.click('[data-prb-cell="2026-12-21"]', name="다른 날 칸")
    for nth in (0, 1, 1):
        tab.click("[data-prb-pop-time] button", nth)
    pick_day(tab, "[data-prb-pop-date]", "2026-12-23")
    tab.click(POP_OK)
    tab.click("[data-prb-undo]")
    tab.answer(CONFIRM, 400, '{"success":false,"error":"거절 <b>글</b>"}')
    tab.click(CHIP)
    pick_day(tab, "[data-prb-pop-date]", "2026-12-23")
    tab.click(POP_OK, name="안 되는 확정", ms=SENT)
    tab.real_answer(CONFIRM)
    tab.click(CHIP)
    pick_day(tab, "[data-prb-pop-date]", "2026-12-23")
    tab.click(POP_OK, ms=300)
    tab.snap("확정한 뒤", SENT + READ_AGAIN)


def pc_partner(tab: Tab) -> None:
    tab.go(PAGE)
    wishes(tab)
    for target in ("[data-prb-more]", "[data-prb-log-toggle]"):
        if tab.visible(target).count():
            tab.click(target)
    if tab.visible("[data-prb-revert]").count():
        tab.click("[data-prb-revert]", ms=READ_AGAIN)
    tab.click("[data-prb-fold]")
    tab.reload("접은 채 다시")
    tab.click("[data-prb-fold]")


def tab_partner(tab: Tab) -> None:
    """태블릿은 희망일 판이 서랍 안에 있다."""
    toggle = "[data-prb-drop-toggle]"
    tab.go(PAGE)
    tab.click(toggle)
    tab.click("[data-prb-drop-close]")
    tab.click(toggle)
    wishes(tab)
