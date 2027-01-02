"""도면 상세에서 고객과 주고받는 일. 고객에게 보내기 · 고객컨펌 · 제품 취소를 눌러 본다.

이 컴퓨터에는 알림톡이 없어 보낸 뒤의 답은 정해 둔 것을 준다. 링크를 만드는 일도 그렇다. 서버가 만들 때마다 다른 열쇠를 넣어 주어, 그대로
두면 보낸 글과 저장된 값이 늘 다르게 나온다.
장면의 목록은 `drawing_detail.py` 에 모인다. 도면 상세의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import Desk, picture
from tools.qa.behave.tab import Run, Tab

SEND, SEND_WINDOW, GO = '[data-bar-key="send"]', "#dwCustomerSendModal", "[data-send-submit]"
OK_WINDOW, OK_GO = "#dwCustomerOkModal", "[data-ok-submit]"
TALK, LINK = "**/api/share/send-alimtalk/*", "**/api/share/create/*"
LINK_MADE = """{"success": true, "data": {"share_id": 901, "token": "CLAUDE-TEST-LINK", "url": "https://example.com/s/CLAUDE-TEST-LINK",
 "to_phone": "01000000000", "sms_text": "[CLAUDE-TEST] 도면을 확인해 주세요 https://example.com/s/CLAUDE-TEST-LINK"}}"""


def _send_window(tab: Tab, order: int) -> Desk:
    desk = Desk(tab)
    desk.open(order)
    desk.click(SEND, name="고객에게 보내기 창", ms=1500)
    return desk


def customer_choices(tab: Tab) -> None:
    """번호를 바꾸고 보낼 것과 보낼 길을 골라 본다. 틀린 번호로 눌러 본다."""
    desk = _send_window(tab, 20)
    desk.click("[data-send-phone-toggle]", name="번호 바꾸기")
    desk.write("#dw-send-phone", "12")
    desk.click(GO, name="틀린 번호로 보내기", ms=1500)
    desk.write("#dw-send-phone", "010-0000-1234")
    desk.click(f'{SEND_WINDOW} label[for="dw-send-save-phone"]', name="주문에도 저장")
    labels = tab.page.locator(f"{SEND_WINDOW} .btn-check + label")
    for nth in range(labels.count()):
        desk.click(f"{SEND_WINDOW} .btn-check + label", nth, name=f"고르기 {labels.nth(nth).inner_text().strip()}")
    desk.click("[data-send-phone-toggle]", name="번호 칸 접기")
    desk.click(f"{SEND_WINDOW} [data-bs-dismiss=modal].btn-secondary", name="닫기", ms=1500)


def customer_talk(tab: Tab) -> None:
    """알림톡으로 보낸다. 거절당한 답 · 끊긴 답 · 잘 갔다는 답을 차례로 본다."""
    desk = _send_window(tab, 20)
    tab.answer(LINK, 500, '{"success": false, "error": "network"}')
    desk.click(GO, name="링크를 못 만듦", ms=2500)
    tab.real_answer(LINK)
    tab.answer(LINK, 200, LINK_MADE)
    desk.click(GO, name="보내기는 서버의 답 그대로", ms=3000)
    for name, status, body in (("거절당함", 400, '{"success": false, "error": "no_valid_phone"}'),
                               ("접수 안 됨", 200, '{"success": true, "data": {"sent": false, "error": "vendor_rejected"}}'),
                               ("끊김", 0, ""), ("잘 감", 200, '{"success": true, "data": {"sent": true}}')):
        desk.open(20, f"{name} 앞")
        tab.answer(TALK, status, body)
        desk.click(SEND, name="보내기 창", ms=1200)
        desk.click(GO, name=name, ms=4500)
        tab.real_answer(TALK)


def customer_own_phone(tab: Tab) -> None:
    """내 폰 문자로 보낸다. 컴퓨터에서는 문자 글을 창에 보여 주고 베끼게 한다."""
    tab.context.grant_permissions(["clipboard-read", "clipboard-write"])
    desk = _send_window(tab, 44)
    desk.click(f'{SEND_WINDOW} label[for="dw-send-channel-mine"]', name="내 폰 문자 고르기")
    tab.answer(LINK, 200, LINK_MADE)
    desk.click(GO, name="보내기", ms=3000)
    desk.click("[data-self-sms-copy]", name="문자 내용 복사", ms=900)
    tab.note("베낀 글", tab.page.evaluate("() => navigator.clipboard.readText()").replace(tab.base, "BASE"))
    desk.click(f"{SEND_WINDOW} [data-bs-dismiss=modal].btn-secondary", name="닫기", ms=3500)


def customer_ok(tab: Tab) -> None:
    """고객컨펌을 적는다. 만들 제품과 공장에 보낼 도면을 고른다."""
    desk = Desk(tab)
    desk.open(34)
    desk.click('[data-bs-target="#dwCustomerOkModal"]', name="고객컨펌 창", ms=1500)
    for target, names in (("[data-ok-set]", ("제품 단추 둘째", "제품 단추 첫째")),):
        for nth, name in zip((1, 0), names):
            if tab.visible(target).count() > nth:
                desk.click(target, nth, name=name)
    if tab.visible("[data-ok-final]").count():
        desk.click("[data-ok-final]", 0, name="첫 도면 빼기")
        desk.click("[data-ok-final]", 0, name="첫 도면 다시 넣기")
    if tab.visible("#dw-ok-note").count():
        desk.write("#dw-ok-note", "이대로 해 주세요")
    desk.click(f"{OK_WINDOW} [data-bs-dismiss=modal].dw-fh-btn--quiet", name="닫기", ms=900)
    desk.click('[data-bs-target="#dwCustomerOkModal"]', name="다시 고객컨펌 창", ms=1500)
    desk.click(OK_GO, name="고객컨펌 완료", ms=5000)


def customer_ok_part(tab: Tab) -> None:
    """도면을 보낸 뒤, 제품 하나를 취소로 두고 고객컨펌을 적는다."""
    desk = Desk(tab)
    desk.open(33)
    desk.press('[data-bs-target="#dwTransferModal"]', ms=1200)
    desk.put("#dw-transfer-files", picture("left.png", 51), picture("right.png", 52))
    desk.pick("#dw-transfer-mode", "APPEND")
    for name in ("왼쪽", "오른쪽"):
        desk.click("#btn-submit-transfer", name=f"제품을 묻는 {name} 도면", ms=2500)
        desk.click('#dwTransferModal [data-dc="item"][aria-pressed="false"]', 0, name=f"{name} 도면의 제품", ms=900)
    desk.click("#btn-submit-transfer", name="전달하기", ms=6500)
    desk.click('[data-bs-target="#dwCustomerOkModal"]', name="고객컨펌 창", ms=1500)
    desk.click('[data-ok-set]', 1, name="첫 제품 취소로")
    desk.click("[data-ok-reason]", 0, name="까닭 첫째")
    desk.click("[data-ok-reason]", 1, name="까닭 둘째")
    if tab.visible("[data-ok-note]").count():
        desk.write("[data-ok-note]", "고객이 마음을 바꿈")
    desk.click(OK_GO, name="고객컨펌 완료", ms=5000)


def item_cancel(tab: Tab) -> None:
    """확정한 뒤 제품 하나를 취소한다."""
    desk = Desk(tab)
    desk.open(44)
    desk.unfold("확정 뒤 제품 취소")
    desk.click("[data-item-cancel-uid]", 1, name="둘째 제품 취소 창", ms=1200)
    desk.click('label[for="dw-item-cancel-other"]', name="다른 까닭")
    desk.write("#dw-item-cancel-note", "현장 사정")
    desk.click("#dw-item-cancel-dw-2", name="둘째 도면도 빼기")
    desk.click("[data-item-cancel-submit]", name="제품 취소", ms=4500)


RUNS = [
    *(Run("sales", "pc", act) for act in (customer_choices, customer_talk, customer_own_phone)),
    *(Run("drawing", "pc", act) for act in (customer_ok, customer_ok_part)),
    Run("sales", "pc", item_cancel),
]
