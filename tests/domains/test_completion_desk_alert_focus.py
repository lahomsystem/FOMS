"""PC 완료 화면: 시공 완료 알림으로 연 집은 AS · 재시공이 열려 있어도 시공 사진이 바로 보여야 한다.

사장님 원문(2026-12-18): "송윤환 시공 완료 알람이 왔는데, 뱃지 눌렀을때 송윤환의 시공 완료탭에서 완료된 사진을 보여주는게 아닌".
2026-12-21 부터 AS 접수 · 재시공 집은 완료 칸에 없어서, 알림으로 열어도 '목록에서 하나를 골라 주세요'만 떴다.
완료 칸에는 여전히 넣지 않고(12-21 결정), 자세히 칸에만 그 집을 띄운다. 이름 · 번호는 가짜다.
진짜 크롬 시험은 브라우저가 없는 주 CI 에서 건너뛴다.
"""
from __future__ import annotations

import json

import pytest

from tests.domains.test_completion_as_after_done_photos import _HTML, JS, _payload, _photo

_EMPTY = "목록에서 하나를 골라 주세요"
_DONE_AT = "2026-12-02 18:25"
_REMAKE = {"status": "DRAWING_FIX", "label": "도면 고치는 중", "items_text": "장", "visit_date": "", "visit_label": ""}


def _order(**over) -> dict:
    row = dict(_payload()["orders"][0], id=7001, customer_name="가짜고객", construction_iso="2026-12-02", completed_at=_DONE_AT,
               this_week=False, as_visit_date="", construction_photos=[_photo(i, "construction") for i in range(1, 4)], photo_count=3)
    return dict(row, **over)


CASES = {
    "as_no_visit": _order(status="AS_RECEIVED"),
    "as_other_week": _order(status="AS_RECEIVED", as_visit_date="2026-12-28"),
    "as_this_week": _order(status="AS_RECEIVED", as_visit_date="2026-12-18"),
    "as_done_old": _order(status="AS_COMPLETED", as_completed_date="2026-12-05"),
    "remake_open": _order(status="CONSTRUCTION", remake=_REMAKE),
    "remake_completed": _order(status="COMPLETED", remake=_REMAKE),
    "plain_old": _order(status="COMPLETED"),
}


@pytest.fixture(scope="module")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            chrome = p.chromium.launch()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        yield chrome
        chrome.close()


def _open(browser, orders: list[dict], query: str):
    payload = json.dumps(dict(_payload(), orders=orders), ensure_ascii=False)

    def handle(route):
        url = route.request.url
        if "/api/orders/completion" in url:
            return route.fulfill(status=200, content_type="application/json", body=payload)
        if "/static/js/cs/" in url:
            name = url.split("/static/js/cs/", 1)[1].split("?")[0]
            return route.fulfill(status=200, content_type="application/javascript", body=(JS / name).read_bytes())
        return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=_HTML)

    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.route("**/*", handle)
    page.goto("http://qa.local/page" + query)
    page.wait_for_function("document.querySelector('[data-cmp-detail]').innerText.trim() !== ''")
    return page


@pytest.mark.parametrize("case", CASES)
def test_alert_shows_construction_photos_on_desk(browser, case):
    page = _open(browser, [CASES[case]], "?focus_order=7001&from_alert=1")
    detail = page.inner_text("[data-cmp-detail]")
    assert _EMPTY not in detail and "가짜고객" in detail
    assert page.locator("[data-cmp-detail] .foms-cmp-thumb[data-kind='construction']").count() == 3
    assert "시공 사진 3장" in detail and "AS 사진" not in detail
    if case.startswith(("as_no", "as_other", "as_this", "remake")):  # 완료 칸에는 여전히 넣지 않는다
        assert page.locator("[data-cmp-queue] [data-cmp-pick='7001']").count() == 0
    page.close()


def test_alert_house_stays_until_another_row_is_picked(browser):
    other = _order(id=7002, customer_name="다른집", status="COMPLETED", this_week=True, construction_iso="2026-12-17")
    page = _open(browser, [other, CASES["as_no_visit"]], "?focus_order=7001&from_alert=1")
    assert "가짜고객" in page.inner_text("[data-cmp-detail]")  # 목록 첫 집이 대신 골라지지 않는다
    page.click("[data-cmp-queue] [data-cmp-pick='7002']")
    assert "다른집" in page.inner_text("[data-cmp-detail]")
    page.close()


def test_without_alert_as_house_is_not_pulled_in(browser):
    """대조군: 알림 없이 열면 목록에 없는 AS 집은 뜨지 않는다."""
    page = _open(browser, [CASES["as_no_visit"]], "")
    assert _EMPTY in page.inner_text("[data-cmp-detail]")
    page.close()
