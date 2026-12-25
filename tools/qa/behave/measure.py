"""실측 현황에서 하는 일들. 이 화면의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py measure --data measure …      부르는 법은 same_actions.py 맨 위

알림을 보내는 단추는 누르지 않는다. 태블릿의 입력 양식은 measure_form 이 본다.
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/measurement"
LOOK = Look(page=PAGE, screen=Screen(
    whole=(".erp-measurement-dashboard", "#undatedMeasurementModal"), texts=("body",),
    unseen=("class", "style", "hidden", "onclick", "data-default-orderer", "data-factory2-label", "data-cs-team-short"),
    styled=True, history=True), rest=900)
ROW_OPEN = ".measurement-chevron"
MANAGER = "td.manager-cell"
SHEET_STEP = "[data-meas-sheet-step]"
OPEN_ALL = "[data-meas-glance-all]"
VISIT = "[data-meas-visit-toggle]"
DELIVERY_ROW = "tr:has(.meas-sd-badge) .measurement-chevron"


def rows(tab: Tab) -> None:
    """줄을 펴고 접는다. 다른 날로 옮겨도 펴진다."""
    tab.go(PAGE)
    tab.click_each(ROW_OPEN, 4, 500)
    tab.click(ROW_OPEN)
    tab.go(PAGE + "?date=2026-12-17", "다음 날")
    tab.click(ROW_OPEN)
    tab.back()


def search(tab: Tab) -> None:
    """찾기 · 날짜 · 담당자 칸으로 거른다."""
    tab.go(PAGE)
    for word in ("시험", "없는 손님"):
        tab.visible('input[name="q"]').first.fill(word)
        tab.key("Enter", f"찾기 {word}", 1500)
    tab.go(PAGE)
    tab.pick('select[name="manager_filter"]', 1, ms=1500)
    tab.click('button[type="submit"]:has-text("조회"), form button[type="submit"]', ms=1500)


def undated(tab: Tab) -> None:
    """날짜 없는 주문 창을 연다. 서버가 거절하면 까닭이 뜬다."""
    tab.go(PAGE)
    tab.click("#btn-undated-measurement", ms=1500)
    tab.key("Escape", "닫는다")
    tab.answer("**/undated*", 500, "{}")
    tab.click("#btn-undated-measurement", name="서버가 거절", ms=1500)


def managers(tab: Tab) -> None:
    """담당자 칸을 고치다 그만두고, 고쳐서 저장한다."""
    tab.go(PAGE)
    tab.click(MANAGER)
    tab.key("Escape", "그만둔다")
    tab.click(MANAGER)
    for box in tab.visible(f"{MANAGER} input").all()[:1]:
        box.fill("홍길동")
        tab.key("Enter", "저장한다", 1500)
    tab.reload()


def visits(tab: Tab) -> None:
    """폰의 한눈 목록에서 방문 표시를 켜고 끈다. 거절되면 되돌아간다."""
    tab.go(PAGE)
    tab.click(OPEN_ALL)
    for _ in range(2):
        tab.click(VISIT, ms=1500)
    tab.answer("**/api/**", 500, "{}")
    tab.click(VISIT, name="거절된 방문 표시", ms=1500)


def deliveries(tab: Tab) -> None:
    """함께 가져다줄 AS 건의 담당자와 전달 완료. 거절되면 까닭이 뜬다."""
    tab.go(PAGE)
    tab.click(DELIVERY_ROW)
    tab.pick("[data-meas-sd-manager-select]", 1, ms=1500)
    tab.click("[data-meas-sd-deliver]", ms=1500)
    tab.reload()
    tab.click(DELIVERY_ROW, 1)
    tab.answer("**/sales-delivery", 500, "{}")
    tab.click("[data-meas-sd-deliver]", name="거절된 전달 완료", ms=1500)


def glance(tab: Tab) -> None:
    """폰의 한눈 목록: 갈래를 바꾸고, 모두 보고, 펴고 접는다."""
    tab.go(PAGE)
    tab.click_each("[data-meas-glance-tab]", 4, 600)
    tab.click("[data-meas-glance-tab]")
    tab.click("[data-meas-glance-all]")
    tab.click_each("[data-meas-glance-tog]", 3, 500)
    tab.click_each(".erp-measurement-mobile-date-chip", 2, 1300)


def sheet(tab: Tab) -> None:
    """줄을 눌러 아래 창을 열고, 옆 주문으로 넘기고, 뒤로 가기로 닫는다."""
    tab.go(PAGE)
    tab.click(OPEN_ALL)
    tab.click("[data-meas-glance-row]")
    tab.click(SHEET_STEP, 1)
    tab.click(SHEET_STEP)
    tab.back("뒤로 가면 창이 닫힌다")
    tab.click("[data-meas-glance-row]", 1)
    tab.click("[data-meas-sheet-check]", ms=1500)
    tab.reload()


def leave_and_return(tab: Tab) -> None:
    """다른 화면에 갔다 와도 한 번만 움직인다."""
    tab.go(PAGE)
    tab.go("/regional_dashboard", "지방 주문판")
    tab.back()
    if tab.visible(OPEN_ALL).count():
        tab.click(OPEN_ALL)
        tab.click(VISIT, ms=1500)
    else:
        tab.click(ROW_OPEN)


def tablet_list(tab: Tab) -> None:
    """태블릿 목록의 갈래 단추."""
    tab.go(PAGE)
    tab.click_each("[data-measure-bucket]", 4, 600)


ACTS = (rows, search, undated, managers, deliveries, leave_and_return)
RUNS = [
    *(Run("admin", "pc", act) for act in ACTS),
    *(Run("admin", "phone", act) for act in (glance, sheet, visits, leave_and_return)),
    Run("admin", "tablet", tablet_list),
    Run("viewer", "pc", managers),
    Run("viewer", "phone", glance),
]
