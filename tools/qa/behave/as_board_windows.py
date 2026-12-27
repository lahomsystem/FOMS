"""AS 화면: 창을 여는 장면(사진 · 주변 일정 · 영업 택배 · 완료 날짜 비우기 · 도면 부탁 · 방문 없이 끝냄). 묶음은 `as_board.py` 가 부른다."""
from __future__ import annotations

import json

from tools.qa.behave.as_board_steps import CHART, LIST, attach, only, opened, reopens, set_value, steady_random, write
from tools.qa.behave.tab import Tab

PHOTOS = "#asErpAttachmentsCategoryModal"
NEARBY = "#scheduleSearchModal"
DELIVERY = "#salesDeliveryModal"
CLEAR = ".erp-as-clear-dialog"
REASON = ".foms-reason-sheet"
#: 주변 일정을 찾은 답. 거리는 바깥 지도에 물어야 나와 정해 둔 답을 준다. 20번은 준비물의 시공 주문이다.
FOUND = {"id": 20, "type": "시공", "date": "2026-12-21", "time": "오전", "customer_name": "시공집그대로", "manager": "김철수",
         "address": "시험시 시험구 시험로 7", "lat": 37.5, "lng": 127.0, "dist_km": 1.2, "distance_km": 1.5, "duration_min": 5,
         "score_text": "1.5km · 5분"}
FAR = {**FOUND, "id": 22, "type": "상차", "date": "2026-12-24", "customer_name": "시공집바뀜", "dist_km": 9.8, "lat": None}
AROUND = {"success": True, "by_distance": [FOUND, FAR], "by_date": [FOUND, FAR], "by_combined": [FAR, FOUND],
          "ref_lat": 37.51, "ref_lng": 127.01, "search_radius_km": 30}


def pc_photos(tab: Tab) -> None:
    """사진 창에서 올리고, 도면으로 바꾸고, 닫는다."""
    steady_random(tab)
    only(tab, "홍길동기록")
    tab.click(".as-photos-btn", ms=1800)
    tab.click(f'{PHOTOS} .foms-as-kind [data-as-kind="drawing"]')
    attach(tab, "#as-modal-upload-input", "도면 올림", "도면.png")
    tab.click(f"{PHOTOS} button[title='미리보기']", ms=1500)
    tab.key("Escape", ms=1000)
    if not tab.visible(PHOTOS).count():
        tab.click(".as-photos-btn", name="사진 창 다시 엶", ms=1800)
    tab.click(f"{PHOTOS} button[title='삭제']", ms=2000)
    tab.click("#as-modal-channel-push-btn", ms=1500)
    tab.click("#asPushConfirmModal .btn-secondary, #asPushConfirmModal .btn-close", name="보내지 않음", ms=1000)
    tab.click(f"{PHOTOS} .modal-footer [data-bs-dismiss]", name="사진 창 닫음", ms=1000)


def pc_nearby(tab: Tab) -> None:
    """주변 일정을 찾고, 차례를 바꾸고, 하나를 묶는다."""
    only(tab, "홍길동방문")
    tab.answer("**/api/orders/nearby?*", 200, json.dumps(AROUND))
    tab.click(".find-schedule-btn", ms=2500)
    for order in ("date", "combined", "distance"):
        tab.click(f'#scheduleSortTabs [data-sort="{order}"]')
    write(tab, "#scheduleSearchAddr", "시험시 시험구 시험로 7")
    tab.click("#scheduleSearchRetryBtn", ms=2500)
    reopens(tab, f"{NEARBY} .js-as-schedule-link")


def pc_delivery(tab: Tab) -> None:
    """실측에 태우고, 다른 일정으로 바꾸고, 전달하고, 되돌린다."""
    only(tab, "김철수영업미배정", "&tab=sales_delivery")
    tab.click(".js-as-sd-open", ms=2500)
    for order in ("date", "combined", "distance"):
        tab.click(f'{DELIVERY} [data-sd-sort="{order}"]')
    reopens(tab, "#salesDeliveryResults button")
    only(tab, "김철수영업배정", "&tab=sales_delivery")
    reopens(tab, ".js-as-sd-deliver")
    reopens(tab, ".js-as-sd-undeliver")
    reopens(tab, ".js-as-sd-unassign")


def pc_parcel(tab: Tab) -> None:
    """택배로 보내고 거두고, 바뀐 일정을 그대로 둔다."""
    only(tab, "김철수영업택배", "&tab=sales_delivery")
    reopens(tab, ".js-as-sd-parcel-cancel")
    tab.click(".js-as-sd-open", ms=2500)
    write(tab, "#salesDeliveryCarrier", "시험택배")
    write(tab, "#salesDeliveryTracking", "1234-5678")
    reopens(tab, f"{DELIVERY} .js-as-sd-parcel")
    only(tab, "김철수영업바뀜", "&tab=sales_delivery")
    reopens(tab, ".js-as-sd-ack")
    only(tab, "김철수영업없어짐", "&tab=sales_delivery")
    tab.click(".js-as-sd-open", 1, ms=2500)


def pc_reintake(tab: Tab) -> None:
    """끝난 건의 완료 날짜를 비우면 뜨는 창에서 그만두고, 되돌리고, 새로 접수하는 화면으로 간다."""
    done = '.erp-as-dashboard .editable-date-as[data-field="as_completed_date"]'
    only(tab, "이영희완료", "&tab=completed")
    set_value(tab, done, "", "완료 날짜 비움")
    tab.click(f'{CLEAR} [data-as-clear-choice="cancel"]')
    set_value(tab, done, "", "다시 비움")
    reopens(tab, f'{CLEAR} [data-as-clear-choice="reopen"]')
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
    reopens(tab, f"{REASON} [data-foms-reason-submit]", name="까닭 적고 끝냄")


def pc_cancel(tab: Tab) -> None:
    """AS 를 취소한다."""
    opened(tab, "이영희프리", 39)
    tab.click(f"{CHART} [data-erp-as-cancel]", ms=1500)
    write(tab, f"{REASON} [data-foms-reason-detail]", "잘못 접수함")
    reopens(tab, f"{REASON} [data-foms-reason-submit]", name="까닭 적고 취소")
    tab.go(LIST + "?q=이영희프리", "취소한 뒤")


ACTS = (pc_photos, pc_nearby, pc_delivery, pc_parcel, pc_reintake, pc_drawing, pc_no_visit, pc_cancel)
