"""도면 상세에서 도면을 보내는 일. 전달 창 · 전달 대기 도면 · 전달 취소 · 도면 빼기 · 도면방 보내기를 눌러 본다.

장면의 목록은 `drawing_detail.py` 에 모인다. 도면 상세의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import PDF, WORDS, Desk, picture
from tools.qa.behave.tab import Run, Tab

OPEN, WINDOW = '[data-bs-target="#dwTransferModal"]', "#dwTransferModal"
MODE, NOTE, FILES, GO = "#dw-transfer-mode", "#dw-transfer-note", "#dw-transfer-files", "#btn-submit-transfer"
#: 비교 칸에서 바꿀 도면을 고르는 작은 그림(끝은 "새로 더하기")과 어느 제품 것인지 고르는 단추.
OLD, ITEM = f"{WINDOW} .dc-old", f'{WINDOW} [data-dc="item"]'
YES, NO = "dialog.dfx-dialog .dfx-btn--go", "dialog.dfx-dialog .dfx-btn--cancel"


def _window(tab: Tab, order: int) -> Desk:
    """주문을 열고 전달 창을 띄운다."""
    desk = Desk(tab)
    desk.open(order)
    desk.click(OPEN, name="전달 창", ms=1200)
    return desk


def _confirm_if_asked(desk: Desk) -> None:
    """보내기 전에 한 번 더 묻는 창이 뜨는 주문이면 거절했다가 다시 보낸다."""
    if desk.tab.visible(YES).count():
        desk.click(NO, name="더 확인하기")
        desk.click(GO, name="다시 전달하기", ms=1200)
        desk.click(YES, name="보내기", ms=4500)


def send_first(tab: Tab) -> None:
    """처음 보내는 주문. 파일 없이 눌러 보고, 파일을 넣었다 빼고, 끌어다 놓고 보낸다."""
    desk = _window(tab, 10)
    desk.click(GO, name="파일 없이 전달하기", ms=1200)
    desk.put(FILES, picture("one.png", 1), picture("two.png", 2), PDF)
    desk.click("#dw-transfer-preview [data-file-index]", 1, name="둘째 파일 빼기")
    desk.write(NOTE, "처음 보내는 도면입니다\n확인 부탁드립니다")
    desk.click(GO, name="전달하기", ms=5000)


def send_drop(tab: Tab) -> None:
    """파일을 끌어다 놓는다. 도면이 아닌 파일과 큰 그림도 놓아 본다."""
    desk = _window(tab, 13)
    desk.drop("#dw-transfer-dropzone", picture("drop.png", 3), WORDS)
    desk.drop("#dw-transfer-dropzone", picture("big.png", 4, (4200, 3000)), name="큰 그림 놓기", ms=2500)
    desk.click(f"{WINDOW} [data-bs-dismiss=modal].btn-close", name="닫기")
    desk.click(OPEN, name="다시 열기", ms=1200)
    desk.click(GO, name="전달하기", ms=6000)


def send_more(tab: Tab) -> None:
    """이미 보낸 주문. 방식을 고르지 않고 눌러 보고, 추가로 보낸다."""
    desk = _window(tab, 14)
    desk.put(FILES, picture("more.png", 5))
    desk.click(GO, name="방식 없이 전달하기", ms=1500)
    for mode in ("REPLACE", "APPEND"):
        desk.pick(MODE, mode)
    desk.click(GO, name="추가로 전달하기", ms=5000)


def send_replace(tab: Tab) -> None:
    """바꿀 도면을 이것저것 골라 보고, 화면 가득 견주고, 둘째 장을 바꿔 보낸다."""
    desk = _window(tab, 18)
    desk.pick(MODE, "REPLACE")
    desk.click(GO, name="아무것도 없이 전달하기", ms=1500)
    desk.put(FILES, picture("wrong.png", 4), picture("swap.png", 6))
    desk.click("#dw-transfer-preview [data-file-index]", 0, name="잘못 올린 첫 파일 빼기")
    desk.click(OLD, 0, name="첫 도면 고르기")
    desk.click(OLD, 2, name="새로 더하기")
    desk.click(OLD, 1, name="둘째 도면 고르기")
    desk.click(f'{WINDOW} .dc-view', 0, name="화면 가득 견주기", ms=1200)
    desk.key("Escape", name="화면 가득 닫기", ms=900)
    desk.write(NOTE, "둘째 장을 바꿉니다")
    desk.click(GO, name="바꿔 전달하기", ms=5000)


def send_confirmed(tab: Tab) -> None:
    """고객이 확정한 도면을 바꿔 보낸다. 한 번 더 묻는 창이 뜬다."""
    desk = _window(tab, 21)
    desk.put(FILES, picture("after.png", 7))
    desk.click(OLD, 0, name="첫 도면 고르기")
    desk.write(NOTE, "확정한 뒤에 바꿉니다")
    desk.click(GO, name="전달하기", ms=5000)
    _confirm_if_asked(desk)


def send_factory(tab: Tab) -> None:
    """공장에 들어간 주문. 바꿀 도면과 파일마다 공장을 골라 보낸다."""
    desk = _window(tab, 23)
    desk.pick(MODE, "REPLACE")
    desk.put(FILES, picture("factory.png", 8))
    for nth, name in enumerate(("첫 도면과 바꿈", "둘째 도면과 바꿈")):
        desk.click(OLD, nth, name=name)
    desk.click(f"{WINDOW} .dsf-sel__b", 1, name="다른 공장 고르기")
    desk.click(GO, name="글 없이 전달하기", ms=1800)
    desk.write(NOTE, "손잡이 자리를 바꿨습니다")
    desk.click(GO, name="제품 없이 전달하기", ms=1800)
    desk.click(ITEM, 1, name="둘째 제품 고르기")
    desk.click(GO, name="전달하기", ms=5000)
    _confirm_if_asked(desk)


def send_changed(tab: Tab) -> None:
    """공장에 들어간 주문에 고친 표시만 바꿔 가며 창을 살핀다. 보내지는 않는다."""
    desk = _window(tab, 40)
    options = tab.page.locator(f"{MODE} option").evaluate_all("all => all.map(one => one.value).filter(Boolean)")
    for mode in options:
        desk.pick(MODE, mode)
    desk.put(FILES, picture("look.png", 9))
    for nth in range(min(3, tab.visible(OLD).count())):
        desk.click(OLD, nth, name=f"바꿀 도면 {nth + 1}")
    desk.click(f"{WINDOW} [data-bs-dismiss=modal].btn-secondary", name="취소")


def waiting_pick(tab: Tab) -> None:
    """마법사가 넣어 둔 대기 도면을 고르고 풀고, 크게 보고 지운다."""
    desk = Desk(tab)
    desk.open(43)
    desk.click(".dw-pending-thumb", 0, name="크게 보기", ms=1500)
    desk.key("Escape", name="크게 보기 닫기", ms=900)
    desk.click(OPEN, name="전달 창", ms=1200)
    desk.click("#dw-pending-select-toggle", name="모두 고르기 누름")
    desk.click("#dw-pending-select-toggle", name="모두 고르기 한 번 더")
    desk.click(".dw-pending-checkbox", 0, name="첫째 네모")
    desk.click(f"{WINDOW} [data-bs-dismiss=modal].btn-close", name="창 닫기")
    desk.refuse()
    desk.click(".dw-pending-del", 0, name="지우기 거절")
    desk.note_asked()
    desk.click(".dw-pending-del", 0, name="지우기", ms=3000)


def waiting_send(tab: Tab) -> None:
    """마법사가 넣어 둔 대기 도면을 보낸다."""
    desk = _window(tab, 34)
    if tab.visible(MODE).count():
        desk.pick(MODE, "APPEND")
    desk.write(NOTE, "마법사로 그린 도면")
    desk.click(GO, name="전달하기", ms=5000)
    _confirm_if_asked(desk)


def send_cancel(tab: Tab) -> None:
    """전달을 거둔다. 묻는 창에서 한 번 거절한다."""
    desk = Desk(tab)
    desk.open(14)
    desk.refuse()
    desk.click("#btn-cancel-transfer", name="전달 취소 거절")
    desk.note_asked()
    desk.click("#btn-cancel-transfer", name="전달 취소", ms=4000)


def send_cancel_told(tab: Tab) -> None:
    """고객에게 이미 보낸 도면의 전달을 거두려 하면 뜨는 창. 닫았다가 다시 열어 거둔다."""
    desk = Desk(tab)
    desk.open(45)
    desk.click("#btn-cancel-transfer", name="전달 취소", ms=1200)
    desk.click("#dwCancelWarnModal .btn-secondary", name="닫기", ms=1000)
    desk.click("#btn-cancel-transfer", name="다시 전달 취소", ms=1200)
    desk.click("[data-cancel-transfer-confirm]", name="그래도 취소", ms=4000)


def send_partner_options(tab: Tab) -> None:
    """협력사가 고른 옵션을 고쳐 보낸다. 까닭 없이 눌러 보고, 까닭을 적어 보낸다."""
    desk = _window(tab, 46)
    desk.put(FILES, picture("option.png", 5))
    desk.write("[data-po-review] .pp-optline--custom input", "선반 둘 더")
    desk.click(GO, name="까닭 없이 전달하기", ms=1500)
    desk.write("[data-po-review] .pp-opt-diff input", "고객이 바꿔 달라고 함")
    desk.click(GO, name="전달하기", ms=5000)


def send_remove_one(tab: Tab) -> None:
    """보낸 도면 한 장을 뺀다."""
    desk = Desk(tab)
    desk.open(19)
    desk.click("[data-dw-remove-one]", 0, name="빼기 창", ms=1000)
    desk.write("#dwRemoveOneReason", "잘못 올린 도면")
    desk.click("[data-dw-remove-submit]", name="빼기", ms=4000)


def send_room(tab: Tab) -> None:
    """채널톡 도면방에 보낸다. 이 컴퓨터에는 채널톡이 없어 답을 바꿔 가며 본다."""
    road = "**/api/channel/push-manual"
    desk = Desk(tab)
    desk.open(18)
    button = "#dw-btn-drawing-room-push"
    desk.click(button, name="도면방 보내기", ms=2000)
    for name, status, body in (
            ("두 방에 보냈다는 답", 200, '{"success": true, "files_count": 2, "manager_room_sent": true}'),
            ("도면방에만 보냈다는 답", 200, '{"success": true, "files_count": 2, "message": "담당자 방에는 보내지 못했습니다"}'),
            ("담당자 방을 못 찾았다는 답", 409, '{"success": false, "error": "manager_room_unresolved", "message": "담당자 방이 없습니다."}'),
            ("바뀐 내용을 적으라는 답", 400, '{"success": false, "message": "재전송 시 변경 내용을 적어 주세요."}'),
            ("연결이 끊김", 0, "")):
        tab.answer(road, status, body)
        desk.reply("손잡이 자리를 바꿨습니다")
        desk.click(button, name=name, ms=2000)
        desk.note_asked()
        tab.real_answer(road)


def send_stray(tab: Tab) -> None:
    """확정한 주문의 도면 칸에 따로 올라온 파일을 지운다."""
    desk = Desk(tab)
    desk.open(6)
    for nth in (1, 2):
        desk.attach(6, picture(f"stray-{nth}.png", 8 + nth), category="drawing", ack_drawing_final="1")
    desk.open(6, "따로 올라온 파일")
    desk.refuse()
    desk.click("[data-dw-stray-delete]", 0, name="지우기 거절")
    desk.note_asked()
    desk.click("[data-dw-stray-delete]", 0, name="지우기", ms=2500)
    desk.click("[data-dw-stray-delete]", 0, name="마지막 것 지우기", ms=2500)


def send_factory_marks(tab: Tab) -> None:
    """도면 장마다 만드는 공장을 고른다. 다 만든 공장이면 막는 창이, 이미 내려간 도면이면 묻는 창이 뜬다."""
    desk = Desk(tab)
    for order in (41, 40, 14):
        desk.open(order)
        desk.click(".erp-pro .dsf-sel__b", 1, name="둘째 공장", ms=2000)
        if tab.visible("dialog.dsf-dialog").count():
            desk.click("dialog.dsf-dialog .dsf-dialog__btn", 0, name="창 닫기")
            desk.click(".erp-pro .dsf-sel__b", 1, name="둘째 공장 다시", ms=2000)
            last = tab.visible("dialog.dsf-dialog .dsf-dialog__btn").count() - 1
            desk.click("dialog.dsf-dialog .dsf-dialog__btn", max(last, 0), name="창의 마지막 단추", ms=2500)


def send_item_link(tab: Tab) -> None:
    """제품마다 시공일이 다른 주문. 올린 파일이 어느 제품 것인지 고르고 보낸다. 목록의 앞 두 줄은 대기 시트다."""
    desk = Desk(tab)
    desk.open(33)
    desk.edit_order(33, second_day="2027-01-05")
    desk.open(33, "시공일이 둘")
    desk.click(OPEN, name="전달 창", ms=1200)
    desk.put(FILES, picture("left.png", 11), picture("right.png", 12))
    desk.click(GO, name="제품 없이 전달하기", ms=1500)
    for row, nth, name in ((2, 0, "첫 파일은 첫 제품"), (2, 1, "둘째 제품으로 바꿈"), (2, 0, "첫 제품 다시"), (3, 1, "둘째 파일은 둘째 제품")):
        desk.click(f"{WINDOW} .dc-list button", row, name=f"{row + 1}번 도면 보기")
        desk.click(ITEM, nth, name=name)
    desk.write(NOTE, "제품마다 나눠 보냅니다")
    desk.click(GO, name="전달하기", ms=5000)


#: 창을 살피기만 하는 장면을 주문을 바꾸는 장면보다 앞에 둔다. 같은 주문을 여러 장면이 차례로 쓴다.
RUNS = [Run("drawing", "pc", act) for act in (
    send_first, send_drop, send_more, send_cancel, send_cancel_told, send_partner_options, send_room, send_replace, send_confirmed, send_changed, send_factory, waiting_pick, waiting_send,
    send_remove_one, send_factory_marks)] + [Run("admin", "pc", act) for act in (send_stray, send_item_link)]
