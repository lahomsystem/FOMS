"""지도에서 하는 일들. 지도의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py site_map --data site_map …      부르는 법은 same_actions.py 맨 위

바깥 지도는 막혀 있어서 서버가 만든 지도로 견준다. 카카오 지도의 핀은 tests/frontend/site_map 이 가짜 지도로 견준다.
"""
from __future__ import annotations

import json

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

DAY = "/map_view?dashboard=measurement&date=2026-12-16"
AS_MAP = "/map_view?dashboard=as"
SHIP_MAP = "/map_view?dashboard=shipment&date=2026-12-24"
LOOK = Look(page=DAY, screen=Screen(
    whole=(".header-bar", ".map-right-panel", ".fmm-detail-sheet", "#geocode-poll-banner", "#map-truncate-banner", "#mapAddressSearchModal",
           "#map-manager-dropdown"),
    texts=("body",), unseen=("class", "style", "hidden", "data-map-action", "onclick", "placeholder"), styled=True, history=True), rest=900)
ROWS = "#order-list-content .order-item"
CLOSE_DETAIL = "#order-detail-panel .order-detail-header button"
MANAGER = "#order-list-content .btn-map-assign-manager"
ADDRESS = "#order-list-content .btn-edit-address"
HEAD = ".map-right-panel .order-list-header"


FOUND = [{"road_address_name": "서울 시험로 77", "address_name": "서울 시험동 7", "building_name": "시험아파트", "region_3depth_name": "시험동"},
         {"road_address_name": "", "address_name": "서울 시험동 8", "building_name": "", "region_3depth_name": ""}]


def _open_still(tab: Tab) -> None:
    """지도를 열고 좌표를 다시 묻는 일을 멈춘다. 그냥 두면 몇 초마다 목록이 새로 그려져 고치던 칸이 닫힌다."""
    tab.go(DAY)
    tab.visible("#geocode-poll-banner .btn-close").first.click()
    tab.page.wait_for_timeout(500)


def _fill(tab: Tab, box: str, word: str) -> None:
    """글을 적고 엔터를 누른다."""
    tab.page.locator(box).fill(word)
    tab.key("Enter", f"{box} {word!r}", on=box)


def filters(tab: Tab) -> None:
    """날짜 · 상태 · 담당자 · 검색 칸으로 거른다."""
    tab.go("/map_view?date=2026-12-16")
    for value in ("MEASURE", "DRAWING", "ALL"):
        tab.pick("#status-filter", value)
    for word in ("시험실측", "없는사람", ""):
        _fill(tab, "#manager-filter", word)
    for word in ("시험로 14", "101호", "<b>", ""):
        _fill(tab, "#map-search-input", word)
    tab.click('button[title="검색"]')
    tab.click('button[title="새로고침"]')
    tab.key("F5", "F5 는 지도만 다시 받는다")


def as_filters(tab: Tab) -> None:
    """AS 지도의 거르는 칸과 초기화 단추."""
    tab.go(AS_MAP)
    for box, values in (("#as-bucket-filter", ("pending", "visit_confirmed", "")), ("#as-avail-days-filter", ("weekend", "unknown")),
                        ("#as-avail-time-filter", ("am", ""))):
        for value in values:
            tab.pick(box, value)
    tab.click("#map-filter-reset")
    for nth in range(3):
        tab.click(ROWS, nth)
    tab.click("#order-list-content .as-round-chip, #order-list-content [data-as-chart]")


def orders(tab: Tab) -> None:
    """주문을 골라 상세를 보고 닫는다. ESC 는 상세를 먼저 닫는다."""
    tab.go(DAY)
    tab.click_each(ROWS, 16, 500)
    tab.click(CLOSE_DETAIL)
    tab.click(ROWS, 2)
    tab.key("Escape", "상세가 닫힌다")


def ship_orders(tab: Tab) -> None:
    """출고 지도의 주문을 고른다."""
    tab.go(SHIP_MAP)
    tab.click_each(ROWS, 6, 500)


def managers(tab: Tab) -> None:
    """담당자를 직접 적어 저장하고, 목록에서 고르고, 지운다. Esc 는 옛것도 새것도 앞 화면으로 돌아가 버려 누르지 않는다."""
    _open_still(tab)
    tab.click(MANAGER)
    for word in ("시험", "시험실측"):
        tab.page.locator(".map-manager-edit__input").first.fill(word)
        tab.snap(f"담당자 칸에 {word}")
    tab.click(".map-manager-edit__button.btn-primary", name="저장", ms=1500)
    tab.click(MANAGER, 1)
    tab.click(".map-manager-edit__button:has(.fa-list)", name="저장된 담당자 목록")
    tab.click(".map-manager-dropdown__item", name="목록에서 고름", ms=1500)
    tab.click(MANAGER, 2)
    tab.click(".map-manager-edit__button:has(.fa-times)", name="지움", ms=1500)
    tab.reload()


def addresses(tab: Tab) -> None:
    """주소 창에서 찾고, 고르고, 저장한다. 찾는 답은 정해 둔 것을 준다."""
    _open_still(tab)
    tab.click(ADDRESS, 3)
    tab.click("#map-address-search-btn", name="빈 글로 찾기")
    for word, found in (("없는 주소", []), ("서울 시험로 77", FOUND)):
        tab.answer("**/api/address/search*", 200, json.dumps({"success": True, "results": found}))
        tab.page.locator("#map-address-query").fill(word)
        tab.click("#map-address-search-btn", name=f"찾기 {word}", ms=1200)
    tab.click("#map-address-results .list-group-item")
    tab.page.locator("#map-address-detail").fill("202호")
    tab.click("#map-address-apply-btn", ms=1500)
    tab.reload()


def refused(tab: Tab) -> None:
    """서버가 거절하거나 끊겼을 때."""
    tab.go(DAY)
    tab.answer("**/api/orders/*/structured*", 500, "{}")
    tab.answer("**/api/orders/*", 0, "")
    tab.click(ROWS, 1)
    tab.answer("**/api/map_data*", 500, "<h1>고장</h1>", "text/html")
    tab.answer("**/api/generate_map*", 0, "")
    tab.click('button[title="새로고침"]')
    tab.real_answer("**/api/generate_map*")
    tab.real_answer("**/api/map_data*")
    tab.click("#map-content .btn-primary", name="다시 시도")


def leave(tab: Tab) -> None:
    """닫기를 누르면 지도를 연 화면으로 돌아간다."""
    for path in (AS_MAP, SHIP_MAP, DAY):
        tab.go(path)
        tab.click('button[title="닫기"]', ms=2500)


def phone_sheet(tab: Tab) -> None:
    """아래 창을 눌러 올리고 내린다. 상세는 화면을 덮고, 뒤로 가기로 닫힌다."""
    _open_still(tab)
    for _ in range(4):
        tab.click(HEAD)
    tab.click(ROWS)
    tab.back("뒤로 가면 상세가 닫힌다")
    tab.click(ROWS, 1)
    tab.click(CLOSE_DETAIL)
    tab.click(MANAGER)
    tab.click(ADDRESS, 1)


ACTS = (filters, as_filters, orders, ship_orders, managers, addresses, refused, leave)
RUNS = [
    *(Run("admin", "pc", act) for act in ACTS),
    *(Run("admin", "phone", act) for act in (phone_sheet, orders, addresses, as_filters, leave)),
    Run("viewer", "pc", managers),
    Run("measurer", "tablet", orders),
]
