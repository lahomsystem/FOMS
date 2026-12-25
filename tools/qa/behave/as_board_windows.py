"""AS 화면: 창을 여는 장면(사진 · 주변 일정 · 영업 택배 · 다시 접수 · 도면 부탁 · 방문 없이 끝냄). 묶음은 `as_board.py` 가 부른다."""
from __future__ import annotations

from tools.qa.behave.as_board_steps import CHART, LIST, attach, only, opened, set_value, write
from tools.qa.behave.tab import Tab

PHOTOS = "#asErpAttachmentsCategoryModal"
NEARBY = "#scheduleSearchModal"
DELIVERY = "#salesDeliveryModal"
SHEET = "#erp-as-reintake-sheet"


def pc_photos(tab: Tab) -> None:
    """사진 창에서 올리고, 도면으로 바꾸고, 차례를 바꾸고, 닫는다."""
    only(tab, "홍길동기록")
    tab.click(".as-photos-btn", ms=1800)
    tab.click(f'{PHOTOS} .foms-as-kind [data-as-kind="drawing"]')
    attach(tab, "#as-modal-upload-input", "도면 올림", "도면.png")
    tab.click(f"{PHOTOS} .as-attach-nudge", 1, ms=1500)
    tab.click(f"{PHOTOS} .as-kind-flip", ms=1500)
    tab.click("#as-modal-channel-push-btn", ms=1500)
    tab.click("#asPushConfirmModal .btn-secondary, #asPushConfirmModal .btn-close", name="보내지 않음", ms=1000)
    tab.click(f"{PHOTOS} .modal-footer [data-bs-dismiss]", name="사진 창 닫음", ms=1000)


def pc_nearby(tab: Tab) -> None:
    """주변 일정을 찾고, 차례를 바꾸고, 하나를 묶는다."""
    only(tab, "홍길동대기")
    tab.click(".find-schedule-btn", ms=2500)
    for order in ("date", "combined", "distance"):
        tab.click(f'#scheduleSortTabs [data-sort="{order}"]')
    write(tab, "#scheduleSearchAddr", "시험시 시험구 시험로 7")
    tab.click("#scheduleSearchRetryBtn", ms=2500)
    tab.click(f"{NEARBY} .js-as-schedule-link", ms=2500)


def pc_delivery(tab: Tab) -> None:
    """실측에 태우고, 다른 일정으로 바꾸고, 전달하고, 되돌린다."""
    only(tab, "김철수영업미배정", "&tab=sales_delivery")
    tab.click(".js-as-sd-open", ms=2500)
    for order in ("date", "combined", "distance"):
        tab.click(f'{DELIVERY} [data-sd-sort="{order}"]')
    tab.click("#salesDeliveryResults button", ms=2500)
    only(tab, "김철수영업배정", "&tab=sales_delivery")
    tab.click(".js-as-sd-deliver", ms=2000)
    tab.click(".js-as-sd-undeliver", ms=2000)
    tab.click(".js-as-sd-unassign", ms=2000)


def pc_parcel(tab: Tab) -> None:
    """택배로 보내고 거두고, 바뀐 일정을 그대로 둔다."""
    only(tab, "김철수영업택배", "&tab=sales_delivery")
    tab.click(".js-as-sd-parcel-cancel", ms=2000)
    tab.click(".js-as-sd-open", ms=2500)
    write(tab, "#salesDeliveryCarrier", "시험택배")
    write(tab, "#salesDeliveryTracking", "1234-5678")
    tab.click(f"{DELIVERY} .js-as-sd-parcel", ms=2000)
    only(tab, "김철수영업바뀜", "&tab=sales_delivery")
    tab.click(".js-as-sd-ack", ms=2000)
    only(tab, "김철수영업없어짐", "&tab=sales_delivery")
    tab.click(".js-as-sd-open", 1, ms=2500)


def pc_reintake(tab: Tab) -> None:
    """끝난 건의 접수 날짜를 고쳐 다시 접수 창을 열고, 빈 채로 · 적어서 접수한다."""
    only(tab, "이영희완료", "&tab=completed")
    if not tab.click("[data-as-reintake-open]", ms=1500):
        set_value(tab, '.erp-as-dashboard .editable-date-as[data-field="as_received_date"]', "2026-12-16", "접수 날짜 바꿈", 1800)
    tab.click(f"{SHEET} [data-as-reintake-submit]", name="빈 채로 접수")
    write(tab, f"{SHEET} [data-as-reintake-content]", "문이 또 내려앉음 <b>")
    tab.click(f"{SHEET} label[for='erp-as-reintake-recurrence']")
    tab.click(f'{SHEET} [data-as-reintake-billing="paid"]')
    write(tab, f"{SHEET} [data-as-reintake-amount]", "50000")
    attach(tab, f"{SHEET} [data-as-reintake-files]", "사진 고름", "다시.png")
    tab.click(f"{SHEET} [data-as-reintake-submit]", name="다시 접수", ms=3500)


def pc_drawing(tab: Tab) -> None:
    """도면팀에 부탁하는 창을 열고 닫고, 적어서 보낸다."""
    only(tab, "홍길동오늘")
    tab.click(".erp-as-drawing-req-btn", ms=1200)
    tab.key("Escape")
    tab.click(".erp-as-drawing-req-btn", name="다시 엶", ms=1200)
    write(tab, ".erp-as-drawing-req-pop textarea", "문짝 도면 부탁")
    tab.click(".erp-as-drawing-req-pop .erp-pro-btn--primary", name="부탁 보냄", ms=2000)


def pc_no_visit(tab: Tab) -> None:
    """방문 없이 끝내는 까닭을 묻는 창에서 그만두고, 다시 열어 끝낸다."""
    only(tab, "이영희협력")
    tab.click("[data-erp-as-close-no-visit]", ms=1200)
    tab.key("Escape")
    tab.click("[data-erp-as-close-no-visit]", name="다시 엶", ms=1200)
    write(tab, "dialog[open] textarea, .modal.show textarea, .offcanvas.show textarea", "전화로 해결")
    tab.click("dialog[open] .btn-primary, .modal.show .btn-primary, .offcanvas.show .btn-primary", name="까닭 적고 끝냄", ms=2000)


def pc_cancel(tab: Tab) -> None:
    """AS 를 취소한다."""
    opened(tab, "이영희프리", 53)
    tab.click(f"{CHART} [data-erp-as-cancel]", ms=1500)
    tab.click(f"{CHART} .as-sales-delivery-btn", ms=2000)
    tab.go(LIST + "?q=이영희프리", "취소한 뒤")


ACTS = (pc_photos, pc_nearby, pc_delivery, pc_parcel, pc_reintake, pc_drawing, pc_no_visit, pc_cancel)
