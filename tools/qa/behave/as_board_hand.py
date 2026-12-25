"""AS 화면: 휴대폰과 태블릿에서 누르는 장면. 묶음은 `as_board.py` 가 부른다."""
from __future__ import annotations

from tools.qa.behave.as_board_steps import CHART, LIST, OPEN_CARD, SUBMIT, TEXT, attach, card, only, set_value, write
from tools.qa.behave.tab import Tab

TILE = '.editable-date-as[data-field="as_visit_date"]'


def phone_list(tab: Tab) -> None:
    """거르는 서랍과 찾기."""
    only(tab, "홍길동")
    tab.click(".erp-as-mobile-controls__open")
    tab.pick("#erp-as-mobile-billing", "free")
    tab.click("#erp-as-mobile-filter-drawer .erp-pro-btn--primary", ms=2000)
    write(tab, "#erp-as-mobile-search", "이영희")
    tab.click(".erp-as-mobile-controls__submit", ms=2000)
    tab.back()


def phone_record(tab: Tab) -> None:
    """카드를 펴고 기록을 더한다."""
    only(tab, "이영희전화")
    tab.click(OPEN_CARD, ms=1800)
    write(tab, TEXT, "휴대폰에서 적음")
    tab.click(SUBMIT, ms=1800)
    tab.click(OPEN_CARD, name="카드 접음")
    tab.click(f"{CHART} .as-timeline__more")


def phone_card(tab: Tab) -> None:
    """날짜 타일, 방문 가능 시간, 사진, 주변 일정, 미결."""
    only(tab, "홍길동미결")
    set_value(tab, f".erp-as-dashboard {TILE}", "2026-12-22", "방문 날짜 바꿈", 1800)
    tab.click(".erp-as-avail-chip")
    tab.click('.erp-as-avail-pop [data-act="save"]', ms=1500)
    tab.click(".as-photos-btn", ms=1800)
    attach(tab, "#as-modal-upload-input", "사진 올림", "폰.png")
    tab.click("#asErpAttachmentsCategoryModal .modal-footer [data-bs-dismiss]", ms=1000)
    tab.click(".find-schedule-btn", ms=2500)
    tab.click("#scheduleSearchModal .btn-close", ms=1000)
    tab.click(".as-pending-btn", ms=1500)


def phone_camera(tab: Tab) -> None:
    """촬영 창을 열고 닫는다."""
    only(tab, "홍길동기록")
    tab.click("[data-foms-as-camera-open]", ms=1500)
    tab.click("[data-foms-as-camera-close]", ms=800)
    tab.click(f"{card(19)} .as-photos-btn", ms=1500)


def phone_drift(tab: Tab) -> None:
    only(tab, "홍길동묶음둘다")
    tab.click(".js-as-drift-relink, .js-as-drift-ack, .js-as-drift-unlink", ms=2000)


def tablet_cards(tab: Tab) -> None:
    """태블릿 카드에서 일정을 바꾸고, 사진을 보고, 끝낸다."""
    only(tab, "김철수시공팀")
    for size in ("40", "56", "48"):
        tab.click(f'.foms-density-toggle__btn[data-density="{size}"]')
    tab.click(".foms-as-compare-reschedule")
    set_value(tab, f".foms-as-compare-visit__date, {TILE}", "2026-12-23", "일정 바꿈", 1800)
    tab.click(".as-photos-btn", ms=1500)
    tab.click("#asErpAttachmentsCategoryModal .modal-footer [data-bs-dismiss]", ms=1000)
    tab.click(".find-schedule-btn", ms=2500)
    tab.click("#scheduleSearchModal .btn-close", ms=1000)
    tab.click(".foms-as-compare-complete", ms=2000)
    tab.click("dialog[open] button, .modal.show .btn-primary", name="묻는 창", ms=1800)
    tab.go(LIST + "?q=김철수시공팀", "끝낸 뒤")


PHONE = (phone_list, phone_record, phone_card, phone_camera, phone_drift)
TABLET = (tablet_cards,)
