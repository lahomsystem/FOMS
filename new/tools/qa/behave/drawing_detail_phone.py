"""휴대폰과 태블릿에서 도면 상세를 눌러 본다. 휴대폰은 PC 와 다른 화면을 그린다.

장면의 목록은 `drawing_detail.py` 에 모인다. 도면 상세의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import Desk, picture
from tools.qa.behave.tab import Run, Tab

ROW, ACT, VIEW = "a.foms-drawing-sheet-row", "[data-drawing-handoff-action={}]", "[data-drawing-handoff-open=current]"
MENU, SEND, CLOSE = ".foms-drawing-action-bar [data-bs-toggle=dropdown]", '[data-bs-target="#dwTransferModal"]', "[data-bs-dismiss=modal].btn-close"


def _more(desk: Desk, target: str, name: str, ms: int = 1500) -> None:
    """아래 단추 줄에 없으면 더보기 안에서 찾아 누른다."""
    if not desk.tab.visible(target).count() and desk.tab.visible(MENU).count():
        desk.click(MENU, name="더보기")
    desk.click(target, name=name, ms=ms)


def phone_sheets(tab: Tab) -> None:
    """도면 목록에서 한 장을 고르고, 크게 보고, 앞뒤 장으로 넘긴다."""
    desk = Desk(tab)
    desk.open(14)
    if tab.visible(ROW).count():
        desk.click(ROW, 1, name="둘째 도면", ms=2500)
    desk.click(VIEW, name="크게 보기", ms=1500)
    desk.key("Escape", name="닫기", ms=900)
    pager = ".foms-drawing-sheet-pager a"
    for nth in range(min(2, tab.visible(pager).count())):
        desk.click(pager, nth, name=f"넘기기 {nth + 1}", ms=2500)
    if tab.visible("details.foms-drawing-material summary").count():
        desk.click("details.foms-drawing-material summary", name="제작 자료 펴기")
    desk.click(".foms-drawing-turn__back", name="돌아가기", ms=3500)


def phone_cancel_told(tab: Tab) -> None:
    """고객에게 이미 보낸 도면의 전달을 거두려 하면 뜨는 창. 닫았다가 다시 열어 거둔다."""
    desk = Desk(tab)
    desk.open(45)
    window = "#dwCancelWarnMobileModal"
    _more(desk, f'[data-bs-target="{window}"]', "전달 취소")
    desk.click(f"{window} [data-bs-dismiss=modal]", 0, name="닫기", ms=1000)
    _more(desk, f'[data-bs-target="{window}"]', "다시 전달 취소")
    desk.click("[data-dw-cancel-warn-confirm]", name="그래도 취소", ms=4000)


def phone_send(tab: Tab) -> None:
    """휴대폰에서 도면을 보내고 거둔다."""
    desk = Desk(tab)
    desk.open(7)
    _more(desk, SEND, "전달 창")
    desk.put("#dw-transfer-files", picture("phone.png", 41))
    desk.write("#dw-transfer-note", "휴대폰에서 보냅니다")
    desk.click("#btn-submit-transfer", name="전달하기", ms=5000)
    desk.refuse()
    _more(desk, ACT.format("cancel"), "전달 취소 거절")
    desk.note_asked()
    _more(desk, ACT.format("cancel"), "전달 취소", 4000)


def phone_ask(tab: Tab) -> None:
    """휴대폰에서 영업이 수정을 요청하고 거둔다."""
    desk = Desk(tab)
    desk.open(19)
    _more(desk, ACT.format("revision"), "수정 요청 창")
    desk.write("#dw-revision-note", "휴대폰에서 요청합니다")
    desk.click("#btn-submit-revision", name="도면을 안 고르고 보내기", ms=1500)
    desk.click("#dw-revision-target-cards .drawing-target-card", 0, name="도면 고르기", ms=1200)
    desk.click("#btn-submit-revision", name="보내기", ms=5000)
    _more(desk, ACT.format("cancel-revision"), "요청 거두기", 4000)


def phone_check(tab: Tab) -> None:
    """휴대폰에서 도면팀이 요청을 반영했다고 표시한다."""
    desk = Desk(tab)
    desk.open(16)
    desk.click(ROW, 0, name="첫 도면", ms=2500)
    desk.click(ACT.format("revision-check"), name="반영함", ms=3500)
    desk.click(ACT.format("revision-check"), name="반영 풀기", ms=3500)


def phone_cancelled_item(tab: Tab) -> None:
    """취소한 제품이 있는 주문과 확정한 주문을 휴대폰에서 연다."""
    desk = Desk(tab)
    for order in (22, 21, 28, 24):
        desk.open(order)


def phone_changed(tab: Tab) -> None:
    """주문이 바뀐 뒤 휴대폰에서 확인한다."""
    desk = Desk(tab)
    desk.open(17)
    desk.edit_order(17, first_item={"spec": "2400 x 600 x 2300", "color": "흰색"})
    desk.open(17, "주문이 바뀐 뒤")
    if tab.visible("[data-dw-order-change-focus]").count():
        desk.click("[data-dw-order-change-focus]", name="바뀐 곳으로")
    desk.click("[data-dw-order-change-ack]", name="바뀐 것 확인", ms=3500)


def phone_customer(tab: Tab) -> None:
    """휴대폰에서 고객에게 보내는 창과 고객컨펌 창을 연다."""
    desk = Desk(tab)
    desk.open(18)
    _more(desk, '[data-bs-target="#dwCustomerSendModal"]', "고객에게 보내기 창")
    desk.click(f"#dwCustomerSendModal {CLOSE}", name="닫기")
    _more(desk, '[data-bs-target="#dwCustomerOkModal"]', "고객컨펌 창")
    desk.click(f"#dwCustomerOkModal {CLOSE}", name="고객컨펌 닫기")


def tablet_look(tab: Tab) -> None:
    """태블릿에서 도면을 크게 보고 전달 창을 연다."""
    desk = Desk(tab)
    desk.open(18)
    desk.click('.drawing-gateway-thumb[data-group-key^="current_"]', name="크게 보기", ms=1500)
    desk.click("#global-viewer-next", name="다음 장")
    desk.click("#global-viewer-close", name="닫기")
    desk.click(SEND, name="전달 창", ms=1200)


RUNS = [
    *(Run("drawing", "phone", act) for act in (phone_sheets, phone_check, phone_cancelled_item, phone_cancel_told, phone_send)),
    *(Run("sales", "phone", act) for act in (phone_customer, phone_ask)),
    Run("admin", "phone", phone_changed),
    Run("drawing", "tablet", tablet_look),
]
