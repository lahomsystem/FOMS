"""도면 한 주문의 상세 화면에서 하는 일들. 여기에는 담당 정하기 · 그림 크게 보기 · 이력 · 서랍 · 셸로 옮겨 다니기를 두고,
나머지는 `drawing_detail_*.py` 에 일마다 나눠 둔다. 도면 상세의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py drawing_detail --data drawing      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_as import RUNS as AS
from tools.qa.behave.drawing_detail_ask import RUNS as ASK
from tools.qa.behave.drawing_detail_customer import RUNS as CUSTOMER
from tools.qa.behave.drawing_detail_desk import BENCH, LOOK, Desk
from tools.qa.behave.drawing_detail_pen import RUNS as PEN
from tools.qa.behave.drawing_detail_phone import RUNS as PHONE
from tools.qa.behave.drawing_detail_send import RUNS as SEND
from tools.qa.behave.drawing_late_answer import hold_answer, let_go
from tools.qa.behave.tab import Run, Tab

__all__ = ["LOOK", "RUNS"]

VIEWER, ASSIGN = "#global-image-viewer", "#detailAssignModal"


def look_assign(tab: Tab) -> None:
    """담당 정하는 창을 열어 사람을 바꾸고 저장한다."""
    desk = Desk(tab)
    desk.open(10)
    desk.click('button[title="담당자 변경"]', name="담당 창", ms=1200)
    desk.click("#detail-draftsman-list input", 1, name="둘째 사람 고르기")
    desk.click(f"{ASSIGN} .btn-secondary", name="취소")
    desk.click('button[title="담당자 변경"]', name="다시 담당 창", ms=1200)
    desk.click("#detail-draftsman-list input", 1, name="둘째 사람 다시")
    desk.click("#btn-save-detail-assign", name="저장", ms=3500)


def look_pictures(tab: Tab) -> None:
    """도면을 크게 보고 넘기고 닫는다."""
    desk = Desk(tab)
    desk.open(14)
    desk.click('.drawing-gateway-thumb[data-group-key^="current_"]', name="크게 보기", ms=1500)
    for key in ("ArrowRight", "ArrowRight", "ArrowLeft"):
        desk.key(key)
    desk.key("Escape", name="닫기")


def look_history(tab: Tab) -> None:
    """이력과 견주는 칸을 펴고, 그 안의 그림을 크게 보고, 이력을 파일로 받는다."""
    desk = Desk(tab)
    desk.open(16)
    desk.unfold("타임라인", "요청사항", "파일 비교")
    for group in ("timeline_", "compare_latest_", "compare_prev_"):
        picture = f'.drawing-gateway-thumb[data-group-key^="{group}"]'
        if not tab.visible(picture).count():
            tab.note("보이지 않는 그림", group)
            continue
        desk.click(picture, name=f"{group} 그림", ms=1500)
        desk.key("Escape", name="닫기", ms=700)
    tab.download("#btn-download-history-json", "이력 받기")
    desk.snap("받은 뒤")


def look_items(tab: Tab) -> None:
    """제품을 바꿔 고르고 제품 값을 베낀다. PDF 도면 칸은 눌러도 커지지 않는다."""
    tab.context.grant_permissions(["clipboard-read", "clipboard-write"])
    desk = Desk(tab)
    desk.open(23)
    desk.unfold("공장 진행")
    desk.click("[data-dw-rail-index]", 1, name="둘째 제품")
    desk.click(".dw-product-info-form .form-control[readonly]", 0, name="값 베끼기")
    tab.note("베낀 글", tab.page.evaluate("() => navigator.clipboard.readText()"))
    desk.open(5)
    desk.click(".drawing-gateway-thumb:has(.fa-file)", name="PDF 칸 누르기", ms=2500)


def look_drawer(tab: Tab) -> None:
    """요청 서랍을 열어 거르고, 한 줄을 눌러 그 주문으로 간다."""
    desk = Desk(tab)
    desk.open(10)
    desk.click("[data-dwrd-tab]", name="서랍 열기")
    for nth in range(tab.visible("[data-dwrd-src]").count()):
        desk.click("[data-dwrd-src]", nth, name=f"거르기 {nth + 1}", ms=300)
    desk.click("[data-dwrd-src]", 0, name="모두")
    desk.click("label:has([data-dwrd-opt=unseen])", name="안 본 것만", ms=400)
    desk.click("label:has([data-dwrd-opt=unseen])", name="다시 모두", ms=400)
    if tab.visible("[data-dwrd-dismiss]").count():
        desk.click("[data-dwrd-dismiss]", 0, name="확인 누르기", ms=1500)
    desk.click("[data-dwrd-close]", name="서랍 닫기")
    desk.click("[data-dwrd-tab]", name="다시 서랍 열기")
    desk.click("[data-dwrd-open]", 0, name="요청 한 줄 누르기", ms=4000)


def person_viewer(tab: Tab) -> None:
    """보기만 하는 사람. 보낸 주문과 공장에 들어간 주문을 연다."""
    desk = Desk(tab)
    for order in (14, 23, 28):
        desk.open(order)
    desk.open(14, "다시 주문 14")
    desk.click('.drawing-gateway-thumb[data-group-key^="current_"]', name="크게 보기", ms=1500)


def person_sales(tab: Tab) -> None:
    """영업. 아직 안 보낸 주문 · 요청한 주문 · 확정한 주문 · AS 도면을 연다."""
    desk = Desk(tab)
    for order in (10, 16, 21, 28):
        desk.open(order)


def person_others(tab: Tab) -> None:
    """생산. 공장에 들어간 주문과 고치기를 요청한 주문을 연다."""
    desk = Desk(tab)
    for order in (23, 24, 25, 26):
        desk.open(order)


def _from_board(desk: Desk, order: int) -> None:
    """상세의 이음줄로 작업실에 갔다가, 날짜 판에서 이 주문을 찾아 연다. 문서는 처음 것 그대로다."""
    desk.shell_to(BENCH, "작업실로")
    days = desk.tab.visible("[data-b4-strip] [data-day]")
    for nth in range(days.count()):
        desk.press("[data-b4-strip] [data-day]", nth, ms=250)
        if desk.tab.visible(f'[data-o4="{order}"]').count():
            break
    desk.click(f'[data-o4="{order}"]', name=f"판에서 주문 {order} 고르기")
    desk.shell_to(f"{BENCH}/{order}", f"판에서 주문 {order} 열기")


def shell_other_order(tab: Tab) -> None:
    """상세에서 작업실을 거쳐 다른 주문을 연다. 앞 주문의 창과 듣기가 남아 있으면 뒤 주문에서 누를 때 드러난다."""
    desk = Desk(tab)
    desk.open(32)
    _from_board(desk, 43)
    desk.refuse()
    desk.click(".dw-pending-del", 0, name="대기 도면 지우기 거절")
    desk.note_asked()
    desk.click(".dw-pending-del", 0, name="대기 도면 지우기", ms=3500)
    desk.click('[data-bs-target="#dwTransferModal"]', name="전달 창", ms=1200)
    desk.click("#btn-submit-transfer", name="비운 채 전달하기", ms=1500)
    desk.click("#dwTransferModal [data-bs-dismiss=modal].btn-close", name="창 닫기")
    desk.click('button[title="담당자 변경"], .dw-fh-assign', name="담당 창", ms=1200)
    desk.click(f"{ASSIGN} .btn-secondary", name="담당 창 닫기")


def shell_ask_preview(tab: Tab) -> None:
    """주문 둘을 이어 열며 수정 요청 창의 미리보기 · 값 베끼기 · 크게 보기를 다시 해 본다."""
    tab.context.grant_permissions(["clipboard-read", "clipboard-write"])
    desk = Desk(tab)
    desk.open(14)
    for order in (18, 14):
        _from_board(desk, order)
        desk.click(".dw-product-info-form .form-control[readonly]", 0, name="값 베끼기")
        desk.click('.drawing-gateway-thumb[data-group-key^="current_"]', name="크게 보기", ms=1500)
        desk.key("Escape", name="닫기", ms=900)
        desk.click('[data-bs-target="#dwRevisionModal"]', name="수정 요청 창", ms=1200)
        desk.click("#dw-revision-target-cards .drawing-target-card", 0, name="도면 고르기", ms=1200)
        desk.click("#dw-revision-drawing-preview-stage img", name="미리보기 크게", ms=1500)
        desk.key("Escape", name="미리보기 닫기", ms=900)
        if tab.visible("#dwRevisionModal").count():
            desk.click("#dwRevisionModal [data-bs-dismiss=modal].btn-close", name="요청 창 닫기")
    desk.shell_to(BENCH, "다시 작업실로")
    tab.back("뒤로 가기", 3000)


def shell_leave_saving(tab: Tab) -> None:
    """저장하는 중에 떠난다. 전달을 거두고 답이 오기 전에 현황판으로 옮긴 뒤, 늦게 온 답이 옮겨 간 화면을 건드리는지 본다."""
    desk = Desk(tab)
    desk.open(18)
    hold_answer(tab, "/cancel-transfer")
    desk.click("#btn-cancel-transfer", name="전달 취소를 누르고 답을 기다림", ms=1200)
    desk.shell_to("/erp/dashboard", "답이 오기 전에 현황판으로")
    let_go(tab, "답이 늦게 온 뒤")


RUNS = [
    *(Run("drawing", "pc", act) for act in (look_assign, look_pictures, look_history, look_items, look_drawer)),
    Run("sales", "pc", shell_ask_preview), Run("drawing", "pc", shell_other_order),
    Run("viewer", "pc", person_viewer), Run("sales", "pc", person_sales), Run("foreman", "pc", person_others),
    Run("drawing", "pc", shell_leave_saving),
    *SEND, *PEN, *AS, *CUSTOMER, *ASK, *PHONE,
]
