"""도면 상세에서 고쳐 달라고 하는 일. 영업의 수정 요청 · 공장의 고치기 요청 · 고치는 중 표시 · 주문이 바뀌었다는 띠 · 긴급 호출을 눌러 본다.

장면의 목록은 `drawing_detail.py` 에 모인다. 도면 상세의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import PDF, WORDS, Desk, picture
from tools.qa.behave.tab import Run, Tab

OPEN, WINDOW = '[data-bs-target="#dwRevisionModal"]', "#dwRevisionModal"
TARGET, ALL = "#dw-revision-target-cards .drawing-target-card", f"{WINDOW} button:has-text('전체 선택')"
NOTE, FILES, GO = "#dw-revision-note", "#dw-revision-files", "#btn-submit-revision"


def ask_first(tab: Tab) -> None:
    """고칠 도면을 고르고 참고 그림을 붙여 수정을 요청한다.

    올린 파일의 이름은 서버가 그때그때 새로 짓고, 그 이름이 든 요청의 지문이 DB 에 남는다. 그대로 저장하면 늘 다르게 나오므로 마지막 요청에는
    정해 둔 답을 준다. 서버에 그대로 저장하는 것은 파일 없이 요청하는 `ask_after_final` 이 본다.
    """
    desk = Desk(tab)
    desk.open(18)
    desk.click(OPEN, name="수정 요청 창", ms=1200)
    desk.click(GO, name="아무것도 없이 보내기", ms=1500)
    desk.click(ALL, name="모두 고르기")
    desk.click(f"{WINDOW} button:has-text('전체')", name="모두 고르기 한 번 더")
    desk.click(TARGET, 1, name="둘째 도면 누르기", ms=1200)
    desk.click(TARGET, 0, name="첫 도면 누르기", ms=1200)
    if tab.visible("#dw-revision-drawing-preview-stage img").count():
        desk.click("#dw-revision-drawing-preview-stage img", name="미리보기 크게", ms=1500)
        desk.key("Escape", name="크게 보기 닫기", ms=900)
    if not tab.visible(WINDOW).count():
        desk.click(OPEN, name="다시 수정 요청 창", ms=1200)
    desk.put(FILES, picture("wish.png", 21), PDF, WORDS)
    desk.click("#dw-revision-preview [data-file-index]", 0, name="붙인 파일 하나 빼기")
    desk.write(NOTE, "서랍 폭을 넓혀 주세요\n두 칸으로")
    desk.refuse()
    desk.click(GO, name="보내기 거절", ms=900)
    desk.note_asked()
    tab.answer("**/request-revision", 200, '{"success": true, "message": "도면 수정 요청이 전송됐어요."}')
    desk.click(GO, name="보내기", ms=5000)


def ask_after_final(tab: Tab) -> None:
    """고객이 확정한 뒤에 수정을 요청한다."""
    desk = Desk(tab)
    desk.open(44)
    desk.click(OPEN, name="수정 요청 창", ms=1200)
    desk.click(TARGET, 0, name="첫 도면 고르기", ms=1000)
    desk.write(NOTE, "확정했지만 문 방향을 바꿔 주세요")
    desk.click(GO, name="보내기", ms=5000)


def ask_edit(tab: Tab) -> None:
    """보낸 요청을 고친 뒤 거둔다."""
    desk = Desk(tab)
    desk.open(16)
    desk.click('[data-bar-key="edit_revision"]', name="요청 고치기 창", ms=1200)
    desk.click("#dw-edit-target-1", name="첫 도면 누르기")
    desk.click("#dw-edit-target-2", name="둘째 도면 누르기")
    desk.write("#dw-edit-note", "글을 고쳤습니다")
    desk.put("#dw-edit-new-files", picture("edit.png", 22))
    desk.click("[data-edit-submit]", name="고친 요청 보내기", ms=4500)
    desk.unfold("요청사항")
    desk.refuse()
    desk.click("#btn-cancel-revision", name="요청 거두기 거절")
    desk.note_asked()
    desk.click("#btn-cancel-revision", name="요청 거두기", ms=4000)


def ask_check(tab: Tab) -> None:
    """도면팀이 요청을 반영했다고 표시했다가 푼다."""
    desk = Desk(tab)
    desk.open(16)
    desk.unfold("요청사항", "타임라인")
    desk.click('summary:has-text("요청사항")', name="요청사항 접기", ms=500)
    desk.click('summary:has-text("요청사항")', name="요청사항 다시 펴기", ms=500)
    desk.click(".js-revision-check", name="반영함", ms=3000)
    if not tab.visible(".js-revision-check").count():
        desk.unfold("요청사항")
    desk.click(".js-revision-check", name="반영 풀기", ms=3000)


def _in_dialog(desk: Desk, words: str) -> None:
    """공장 요청의 묻는 창. 닫았다가 다시 열어 답한다."""
    if desk.tab.visible("dialog[open] textarea").count():
        desk.click("dialog[open] .dfx-btn:not(.dfx-btn--cancel)", name="글 없이 누르기")
        desk.write("dialog[open] textarea", words)
    desk.click("dialog[open] .dfx-btn:not(.dfx-btn--cancel)", name="그대로 하기", ms=4000)


def factory_accept(tab: Tab) -> None:
    """공장의 고치기 요청을 받고, 고치기를 시작했다가 그만둔다."""
    desk = Desk(tab)
    desk.open(24)
    desk.unfold("요청사항")
    desk.click('[data-dfr-act="check"]', name="확인함", ms=3500)
    for act, name in (("start", "고치는 중으로"), ("stop", "고치기 그만두기")):
        button = f'[data-dwp-act="{act}"]'
        if not tab.visible(button).count():
            desk.unfold("공장 진행")
        desk.click(button, 0, name=name, ms=1000)
        desk.click("dialog[open] .dfx-btn--cancel", name="닫기")
        desk.click(button, 0, name=f"{name} 다시", ms=1000)
        _in_dialog(desk, "")


def factory_reject(tab: Tab) -> None:
    """공장의 고치기 요청을 까닭을 적어 돌려보낸다."""
    desk = Desk(tab)
    desk.open(25)
    desk.unfold("요청사항")
    desk.click('[data-dfr-act="reject"]', name="돌려보내기 창", ms=1000)
    desk.click("dialog[open] .dfx-btn--cancel", name="닫기")
    desk.click('[data-dfr-act="reject"]', name="돌려보내기 창 다시", ms=1000)
    _in_dialog(desk, "도면이 맞습니다. 치수를 다시 봐 주세요")


def order_changed(tab: Tab) -> None:
    """주문의 치수가 바뀐 뒤 도면팀이 볼 띠를 확인한다."""
    desk = Desk(tab)
    desk.open(17)
    desk.edit_order(17, first_item={"spec": "2400 x 600 x 2300", "color": "흰색"})
    desk.open(17, "주문이 바뀐 뒤")
    if not tab.visible("[data-ack-url]").count():
        desk.unfold("타임라인")
    desk.click("[data-ack-url]", name="바뀐 것 확인", ms=3500)


def urgent_call(tab: Tab) -> None:
    """긴급 호출 창을 열어 본다. 부르지는 않는다."""
    desk = Desk(tab)
    desk.open(40)
    desk.click("[data-dw-urgent-call]", name="긴급 호출 창", ms=2500)
    desk.click("#fomsUrgentCallModal .btn-close", name="닫기")


RUNS = [
    *(Run("sales", "pc", act) for act in (ask_first, ask_after_final)),
    Run("drawing", "pc", ask_check), Run("sales", "pc", ask_edit),
    *(Run("drawing", "pc", act) for act in (factory_accept, factory_reject, urgent_call)),
    Run("admin", "pc", order_changed),
]
