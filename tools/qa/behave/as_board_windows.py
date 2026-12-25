"""AS 화면: 창을 여는 장면(사진 · 주변 일정 · 영업 택배 · 완료 날짜 비우기 · 도면 부탁 · 방문 없이 끝냄). 묶음은 `as_board.py` 가 부른다."""
from __future__ import annotations

from tools.qa.behave.as_board_steps import CHART, LIST, REOPEN_MS, attach, only, opened, set_value, steady_random, write
from tools.qa.behave.tab import Tab

PHOTOS = "#asErpAttachmentsCategoryModal"
NEARBY = "#scheduleSearchModal"
DELIVERY = "#salesDeliveryModal"
CLEAR = ".erp-as-clear-dialog"
REASON = ".foms-reason-sheet"


def pc_photos(tab: Tab) -> None:
    """사진 창에서 올리고, 도면으로 바꾸고, 닫는다."""
    steady_random(tab)
    only(tab, "홍길동기록")
    tab.click(".as-photos-btn", ms=1800)
    tab.click(f'{PHOTOS} .foms-as-kind [data-as-kind="drawing"]')
    attach(tab, "#as-modal-upload-input", "도면 올림", "도면.png")
    tab.click(f"{PHOTOS} button[title='미리보기']", ms=1500)
    tab.key("Escape")
    tab.click(f"{PHOTOS} button[title='삭제']", ms=2000)
    tab.click("#as-modal-channel-push-btn", ms=1500)
    tab.click("#asPushConfirmModal .btn-secondary, #asPushConfirmModal .btn-close", name="보내지 않음", ms=1000)
    tab.click(f"{PHOTOS} .modal-footer [data-bs-dismiss]", name="사진 창 닫음", ms=1000)


def pc_nearby(tab: Tab) -> None:
    """주변 일정을 찾고, 차례를 바꾸고, 하나를 묶는다."""
    only(tab, "홍길동방문")
    tab.click(".find-schedule-btn", ms=2500)
    for order in ("date", "combined", "distance"):
        tab.click(f'#scheduleSortTabs [data-sort="{order}"]')
    write(tab, "#scheduleSearchAddr", "시험시 시험구 시험로 7")
    tab.click("#scheduleSearchRetryBtn", ms=2500)
    tab.click(f"{NEARBY} .js-as-schedule-link", ms=REOPEN_MS)


def pc_delivery(tab: Tab) -> None:
    """실측에 태우고, 다른 일정으로 바꾸고, 전달하고, 되돌린다."""
    only(tab, "김철수영업미배정", "&tab=sales_delivery")
    tab.click(".js-as-sd-open", ms=2500)
    for order in ("date", "combined", "distance"):
        tab.click(f'{DELIVERY} [data-sd-sort="{order}"]')
    tab.click("#salesDeliveryResults button", ms=REOPEN_MS)
    only(tab, "김철수영업배정", "&tab=sales_delivery")
    tab.click(".js-as-sd-deliver", ms=REOPEN_MS)
    tab.click(".js-as-sd-undeliver", ms=REOPEN_MS)
    tab.click(".js-as-sd-unassign", ms=REOPEN_MS)


def pc_parcel(tab: Tab) -> None:
    """택배로 보내고 거두고, 바뀐 일정을 그대로 둔다."""
    only(tab, "김철수영업택배", "&tab=sales_delivery")
    tab.click(".js-as-sd-parcel-cancel", ms=REOPEN_MS)
    tab.click(".js-as-sd-open", ms=2500)
    write(tab, "#salesDeliveryCarrier", "시험택배")
    write(tab, "#salesDeliveryTracking", "1234-5678")
    tab.click(f"{DELIVERY} .js-as-sd-parcel", ms=REOPEN_MS)
    only(tab, "김철수영업바뀜", "&tab=sales_delivery")
    tab.click(".js-as-sd-ack", ms=REOPEN_MS)
    only(tab, "김철수영업없어짐", "&tab=sales_delivery")
    tab.click(".js-as-sd-open", 1, ms=2500)


def pc_reintake(tab: Tab) -> None:
    """끝난 건의 완료 날짜를 비우면 뜨는 창에서 그만두고, 되돌리고, 새로 접수하는 화면으로 간다."""
    done = '.erp-as-dashboard .editable-date-as[data-field="as_completed_date"]'
    only(tab, "이영희완료", "&tab=completed")
    set_value(tab, done, "", "완료 날짜 비움")
    tab.click(f'{CLEAR} [data-as-clear-choice="cancel"]')
    set_value(tab, done, "", "다시 비움")
    tab.click(f'{CLEAR} [data-as-clear-choice="reopen"]', ms=REOPEN_MS)
    only(tab, "이영희지난완료", "&tab=completed")
    set_value(tab, done, "", "지난 완료 비움")
    tab.click(f'{CLEAR} [data-as-clear-choice="new"]', ms=3000)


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
    write(tab, f"{REASON} [data-foms-reason-detail]", "전화로 해결")
    tab.click(f"{REASON} [data-foms-reason-submit]", name="까닭 적고 끝냄", ms=REOPEN_MS)


def pc_cancel(tab: Tab) -> None:
    """AS 를 취소한다."""
    opened(tab, "이영희프리", 39)
    tab.click(f"{CHART} [data-erp-as-cancel]", ms=1500)
    tab.click(f"{CHART} .as-sales-delivery-btn", ms=2000)
    tab.go(LIST + "?q=이영희프리", "취소한 뒤")


ACTS = (pc_photos, pc_nearby, pc_delivery, pc_parcel, pc_reintake, pc_drawing, pc_no_visit, pc_cancel)
