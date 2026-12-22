"""완료 탭: 알림으로 focus_order 가 붙어 들어오면 폰 · 세로 태블릿에서 그 집 사진 보기 창이 바로 열린다.

PC · 가로 태블릿은 예전처럼 focus_order 한 건만 불러와 가운데 '자세히' 칸에 띄운다. 재시공 집은 완료 칸에 없고(12-21),
AS 접수 집은 본 시공일을 고른 날에만 완료 칸에 나온다(12-22). 그래도 알림으로 연 집은 자세히 칸에 시공 사진이 바로 보여야 한다(12-18 사장님 "시공 완료탭에서 완료된 사진").
진짜 크롬 시험은 브라우저가 없는 주 CI 에서 건너뛴다. 이름 · 번호는 가짜다.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.domains.test_completion_as_after_done_photos import _HTML, JS, _payload, _photo

ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_phone_focus_opens_viewer_with_same_media_query_as_css() -> None:
    desk = _read("static/js/cs/completion-desk.js")
    css = _read("static/css/components/foms-completion-field.css")
    query = "(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))"
    assert f"var PHONE_MQ = '{query}';" in desk
    assert "@media (max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))" in css
    assert "ns.openPhoneFocus = function (orderId, mine)" in desk
    assert "ns.openViewer(o, o.status === 'AS_RECEIVED' && !ns.builtBefore(o) ? 'as' : 'construction', 0)" in desk


def test_feed_keeps_normal_list_on_phone_and_focus_only_on_desk() -> None:
    feed = _read("static/js/cs/completion-feed.js")
    assert "ns.openPhoneFocus(focusOrderParam, mineParam)" in feed
    assert "apiParams.set('focus_order', focusOrderParam)" in feed
    # 폰은 focus_order 가 목록 요청에 없으니 기간(최근 30일)이 평소대로 붙는다.
    assert "if (!searchQ && !apiParams.has('focus_order')) p.set('period', period);" in feed


def test_completion_scripts_pins_bumped_and_feed_stays_under_ratchet() -> None:
    scripts = _read("templates/cs/partials/completion_scripts.html")
    assert "completion-desk.js') }}?v=20261222d" in scripts
    assert "completion-feed.js') }}?v=20261222d" in scripts
    assert len(_read("static/js/cs/completion-feed.js").splitlines()) < 300  # 파일 크기 래칫(300줄 이상은 새 큰 파일)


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
    if case.startswith(("as_no", "as_other", "as_this", "remake")):  # 이번 주 목록에는 없다(시공일이 12-02)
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
