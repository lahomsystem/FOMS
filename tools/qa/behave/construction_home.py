"""시공 화면에서 보고 거르고 옮겨 다니는 장면. 저장하는 장면은 `construction_work.py` 에 있다. 시공 화면의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.construction_steps import LOOK as LOOK
from tools.qa.behave.construction_steps import PAGE, ROOT, enter, round_trips, without_dead_panel
from tools.qa.behave.tab import Run, Tab

AWAY = "/erp/completion"
EXPAND = '[data-bs-toggle="collapse"]'
PREVIEW = ".erp-btn-attachments-preview"
CLOSE_MODAL = ".modal.show [data-bs-dismiss]"
DAY_NAV = "[data-ship-days-nav]:not(:disabled)"


def pc_alerts(tab: Tab) -> None:
    """숫자 단추를 눌러 거른다."""
    without_dead_panel(tab)
    tab.go(PAGE)
    for kind in ("urgent", "measurement_d4", "construction_d3", "production_d2"):
        tab.go(PAGE, f"처음 {kind}")
        if tab.visible(f'[data-alert-type="{kind}"]').count():
            tab.click(f'[data-alert-type="{kind}"]', ms=1500)


def pc_rows(tab: Tab) -> None:
    """줄을 펼치고 접고, 첨부를 미리 본다."""
    without_dead_panel(tab)
    tab.go(PAGE)
    tab.click(EXPAND, ms=1500)
    tab.click(EXPAND, ms=900)
    tab.click(EXPAND, 1, ms=1500)
    tab.go(f"{PAGE}?q=시공손님오전", "사진 있는 집")
    # SQLite 는 `= ANY(...)` 를 못 세어 첨부 단추가 나오지 않는다. 그때는 pc-list-attachments.test.ts 가 이 자리를 대신 본다.
    if tab.visible(PREVIEW).count():
        tab.click(PREVIEW, ms=1500)
        tab.click(CLOSE_MODAL, ms=900)
    tab.answer("**/detail-payload*", 500, '{"success":false}')
    tab.click(EXPAND, ms=1500, name="상세를 못 읽음")


def pc_shell(tab: Tab) -> None:
    """세 번 나갔다 온 뒤 줄을 펼치고 뒤로 간다."""
    without_dead_panel(tab)
    round_trips(tab, PAGE, ROOT, AWAY)
    tab.click(EXPAND, ms=1500)
    tab.click('[data-alert-type="construction_d3"]', ms=1500)
    tab.back()
    tab.forward()
    tab.reload()


def tablet_days(tab: Tab) -> None:
    """날짜 띠를 옮기고 하루를 고르고 더 보기를 연다."""
    enter(tab)
    tab.go(PAGE)
    tab.click(DAY_NAV, ms=1500)
    tab.click('[data-ship-day="2026-12-17"]', ms=1500)
    tab.click('[data-ship-day="2026-12-16"]', ms=1500)
    for button in ("[data-ship-more-toggle]", "[data-cons-reload]", "[data-cons-as-too]", "[data-cons-undated]", ".foms-cons-row__open"):
        if tab.visible(button).count():
            tab.click(button, ms=1500)
    tab.back()


def tablet_modes(tab: Tab) -> None:
    """왼쪽 목록이 있는 세 화면(한 집 · 날짜 없는 집 · 찾기)을 열고 날짜 목록으로 돌아간다."""
    enter(tab)
    for query, name in (("focus_order=78", "한 집"), ("undated=1", "날짜 없는 집"), ("q=시공손님", "찾기")):
        tab.go(f"{PAGE}?{query}", name)
        if tab.visible("[data-cwork-more]").count():
            tab.click("[data-cwork-more]", ms=900)
        tab.click("[data-cwork-back]", ms=2500)


def tablet_shell(tab: Tab) -> None:
    enter(tab)
    round_trips(tab, PAGE, ROOT, AWAY)
    tab.click('[data-ship-day="2026-12-17"]', ms=1500)
    tab.back()


def phone_week(tab: Tab) -> None:
    """요일 띠에서 날을 옮기고 집을 열었다가 돌아온다."""
    enter(tab)
    tab.go(PAGE)
    tab.click('.fld-week__day[data-date="2026-12-17"]', ms=1500)
    tab.click('.fld-week__day[data-date="2026-12-16"]', ms=1500)
    tab.click(".fld-card__name", ms=1500)
    tab.back()
    tab.click(".fld-card__name", 1, ms=1500)
    tab.reload()


def phone_tabs(tab: Tab) -> None:
    """현장 상세의 칸을 바꾸고 도면을 연다."""
    enter(tab)
    for order in (1, 78, 99):
        tab.go(f"{PAGE}?focus_order={order}", f"집 {order}")
        for name in ("info", "done", "drawing"):
            if tab.visible(f"#fld-tab-{name}-{order}").count():
                tab.click(f"#fld-tab-{name}-{order}", ms=900)
    tab.go(f"{PAGE}?focus_order=1", "도면 있는 집")
    if tab.visible("[data-fld-thumb]").count():
        tab.click("[data-fld-thumb]", 1 if tab.visible("[data-fld-thumb]").count() > 1 else 0, ms=900)
    tab.click("[data-fld-drawing-stage]", ms=1500)


def phone_filters(tab: Tab) -> None:
    """휴대폰 홈의 거르기를 연다."""
    enter(tab)
    tab.go(PAGE)
    if tab.visible(".erp-mobile-queue-filters__open").count():
        tab.click(".erp-mobile-queue-filters__open", ms=900)
        tab.key("Escape")
    tab.go(f"{PAGE}?q=시공손님", "이름으로 찾음")
    tab.go(f"{PAGE}?view=list", "목록")


def phone_shell(tab: Tab) -> None:
    enter(tab)
    round_trips(tab, PAGE, ROOT, "/erp/shipment")
    tab.click('.fld-week__day[data-date="2026-12-17"]', ms=1500)
    tab.click(".fld-card__name", ms=1500)
    tab.back()


RUNS = [
    Run("admin", "pc", pc_alerts), Run("sales", "pc", pc_alerts), Run("admin", "pc", pc_rows), Run("admin", "pc", pc_shell),
    Run("admin", "tablet", tablet_days), Run("installer", "tablet", tablet_days), Run("admin", "tablet", tablet_modes),
    Run("admin", "tablet", tablet_shell), Run("installer", "phone", phone_week), Run("admin", "phone", phone_week),
    Run("installer", "phone", phone_tabs), Run("admin", "phone", phone_filters), Run("installer", "phone", phone_shell),
]
