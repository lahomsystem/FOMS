"""시공 완료 뒤 AS 가 접수된 집(주문 #6432 꼴)이 완료 탭에서 사라지지 않는다(2026-12-22 사장님).

사장님 답: 12-21 "AS 접수 집은 완료 칸에서 뺀다"를 "본 시공일 칸에는 시공 완료 줄로 보이고 'AS 접수' 배지를 붙인다.
끝난 집 숫자에는 넣지 않는다"로 바꾼다(PC 완료 칸 · 기사 폰 [끝남] · 관리자 폰). 방문 날짜가 없는 AS 접수 집은
접수한 날의 AS 칸에 '방문 날짜 미정'으로 보이고, 방문 날짜가 잡히면 그 날로 옮겨 간다.
진짜 크롬 시험은 브라우저가 없는 주 CI 에서 건너뛴다. 이름 · 번호는 모두 가짜다.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/cs"
SCRIPTS = ["completion-cards.js", "completion-as-visit.js", "completion-day-rows.js", "completion-desk.js", "completion-viewer.js", "completion-remake.js", "completion-feed.js"]
URL = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='8' height='8'/>"


def _photo(i: int) -> dict:
    return {"id": i, "filename": f"p{i}.jpg", "file_type": "image", "category": "construction", "uploader_side": None,
            "view_url": URL, "small_url": URL, "download_url": URL}


def _row(oid: int, name: str, **extra) -> dict:
    base = {"id": oid, "customer_name": name, "workers": ["가짜본기사"], "worker_count": 1, "manager_name": "영업", "items_label": "붙박이장",
            "product_summary": "붙박이장", "address": "", "phone": "", "remaining_summary": "", "as_content_text": "문짝 수평",
            "signature": {"view_url": URL, "small_url": URL}, "as_visit_date": "", "as_received_date": "", "as_completed_date": "",
            "status": "AS_RECEIVED", "construction_iso": "2026-12-21", "completed_at": "2026-12-21 18:00", "this_week": True,
            "construction_photos": [_photo(oid * 10 + i) for i in range(3)], "photo_count": 3, "as_photo_count": 0}
    base.update(extra)
    return base


def _payload(view: str) -> dict:
    orders = [
        # #6432 꼴: 시공 완료 서명 1분 뒤 AS 접수, 방문 날짜 없음
        _row(6432, "방문미정집", as_received_date="2026-12-22"),
        # 방문 날짜가 잡힌 집: 접수한 날이 아니라 방문일 칸으로 간다
        _row(6433, "방문잡힌집", as_received_date="2026-12-22", as_visit_date="2026-12-24"),
        # 대조군: 시공 전에 접수된 AS(완료 시각 없음)는 본 시공일 줄이 없다
        _row(6434, "시공전AS", as_received_date="2026-12-22", completed_at="", construction_iso="", construction_photos=[], photo_count=0),
        # 기사 완료 기록 없이 사무실에서 완료한 뒤 AS 가 걸린 집: 서버가 main_done 을 준다
        _row(6436, "기록없는집", as_received_date="2026-12-22", completed_at="", main_done=True),
        # 대조군: 시공일은 있으나 끝낸 적이 없는 AS
        _row(6437, "안끝난AS", as_received_date="2026-12-22", completed_at="", main_done=False),
        # 대조군: 다 끝난 집은 끝남 숫자에 든다
        _row(6435, "끝난집", status="COMPLETED", construction_iso="2026-12-21"),
    ]
    return {"success": True, "orders": orders, "as_visits": [],
            "data": {"view": view, "today": "2026-12-22", "week": {"total": 4, "done": 1, "as": 3, "left": 0, "label": ""},
                     "options": {"workers": [], "managers": []}}}


def _html(view: str) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8"></head><body>
<div class="erp-completion foms-cmp" data-completion-view="{view}" data-can-finance="false" data-can-upload="false">
<div class="foms-cmp-desk"><div data-cmp-desk-days></div><input type="search" data-cmp-search>
<section data-cmp-queue></section><section data-cmp-detail></section><section data-cmp-asbox></section></div>
<div class="foms-cmp-phone"><div data-cmp-tabs><button data-tab="today"><span class="foms-cmp-tab__num"></span></button>
<button data-tab="done"><span class="foms-cmp-tab__num"></span></button><button data-tab="as"><span class="foms-cmp-tab__num"></span></button></div>
<section data-cmp-ring></section><div id="erp-completion-list"></div><button data-cmp-more hidden></button></div>
</div>""" + "".join(f'<script src="/static/js/cs/{n}"></script>' for n in SCRIPTS) + "</body></html>"


def _open(sync_api, view: str):
    payload = json.dumps(_payload(view), ensure_ascii=False)
    html = _html(view)

    def handle(route):
        url = route.request.url
        if "/api/orders/completion" in url:
            return route.fulfill(status=200, content_type="application/json", body=payload)
        if "/static/js/cs/" in url:
            name = url.split("/static/js/cs/", 1)[1].split("?")[0]
            return route.fulfill(status=200, content_type="application/javascript", body=(JS / name).read_bytes())
        return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)

    p = sync_api.sync_playwright().start()
    try:
        browser = p.chromium.launch()
    except Exception as exc:  # 주 CI 는 브라우저가 없다
        p.stop()
        pytest.skip(f"크롬 없음: {exc}")
    page = browser.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", handle)
    page.goto("http://qa.local/page")
    return p, browser, page, errors


def test_after_done_as_without_visit_shows_on_main_day_pc_with_badge() -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    p, browser, page, errors = _open(sync_api, "boss")
    try:
        page.wait_for_selector("[data-cmp-queue] [data-cmp-pick]")
        page.click("[data-cmp-desk-day='2026-12-21']")  # 본 시공일 12-21
        queue = page.eval_on_selector_all("[data-cmp-queue] [data-cmp-pick]", "els => els.map(e => e.dataset.cmpPick)")
        assert "6432" in queue and "6433" in queue and "6435" in queue and "6434" not in queue
        assert "6436" in queue and "6437" not in queue
        row_text = page.inner_text("[data-cmp-queue] [data-cmp-pick='6432']")
        assert "AS 접수" in row_text and "사진 3" in row_text
        assert "AS 접수" not in page.inner_text("[data-cmp-queue] [data-cmp-pick='6435']")
        page.click("[data-cmp-queue] [data-cmp-pick='6432']")
        detail = page.inner_text("[data-cmp-detail]")
        assert "시공 사진 3장" in detail and "고객 사인" in detail and "AS 접수" in detail
        assert page.locator("[data-cmp-detail] .foms-cmp-thumb[data-kind='construction']").count() == 3
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_as_without_visit_shows_on_received_day_and_moves_with_visit_date() -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    p, browser, page, errors = _open(sync_api, "boss")
    try:
        page.wait_for_selector("[data-cmp-asbox] [data-cmp-pick]")
        page.click("[data-cmp-desk-day='2026-12-22']")  # 접수한 날
        as_ids = page.eval_on_selector_all("[data-cmp-asbox] [data-cmp-pick]", "els => els.map(e => e.dataset.cmpPick)")
        assert "6432" in as_ids and "6433" not in as_ids  # 방문일이 있는 집은 그 날로 간다
        assert "방문 날짜 미정" in page.inner_text("[data-cmp-asbox] [data-cmp-pick='6432']")
        page.eval_on_selector("[data-cmp-desk-day-pick]", "el => { el.value = '2026-12-24'; el.dispatchEvent(new Event('change', { bubbles: true })); }")  # 방문일(날짜 단추는 오늘까지라 달력 칸으로)
        as_ids = page.eval_on_selector_all("[data-cmp-asbox] [data-cmp-pick]", "els => els.map(e => e.dataset.cmpPick)")
        assert "6433" in as_ids and "6432" not in as_ids
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_installer_done_tab_shows_main_day_row_without_counting_it() -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    p, browser, page, errors = _open(sync_api, "field")
    try:
        page.wait_for_selector("[data-cmp-tabs] [data-tab='done'] .foms-cmp-tab__num:text-is('1')")  # 숫자가 그려질 때까지
        assert page.inner_text("[data-cmp-tabs] [data-tab='done'] .foms-cmp-tab__num") == "1"  # 다 끝난 집(6435)만 센다
        page.click("[data-cmp-tabs] [data-tab='done']")
        rows = page.eval_on_selector_all("#erp-completion-list [data-cmp-view]", "els => els.map(e => e.dataset.cmpView)")
        assert "6432" in rows and "6433" in rows and "6435" in rows and "6434" not in rows
        assert "6436" in rows and "6437" not in rows
        assert "AS 접수" in page.inner_text("#erp-completion-list [data-cmp-view='6432']")
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_boss_phone_done_shows_main_day_row_with_badge() -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    p, browser, page, errors = _open(sync_api, "boss")
    try:
        page.wait_for_selector("#erp-completion-list [data-cmp-view]")
        done_ids = page.eval_on_selector_all("#erp-completion-list .is-done-top [data-cmp-view]", "els => els.map(e => e.dataset.cmpView + ':' + e.dataset.kind)")
        assert "6432:construction" in done_ids and "6434:construction" not in done_ids
        assert "6436:construction" in done_ids and "6437:construction" not in done_ids
        assert "AS 접수" in page.inner_text("#erp-completion-list .is-done-top [data-cmp-view='6432']")
        assert errors == []
    finally:
        browser.close()
        p.stop()


@pytest.mark.parametrize(("shipment", "stage", "day", "expected"), [
    ({"main_installers": ["가짜본기사"], "main_installers_until": "2026-12-22"}, "COMPLETED", "2026-12-21", True),
    ({"construction_workers": ["가짜AS기사"]}, "COMPLETED", "2026-12-21", False),  # AS 만 따로 접수된 집
    ({"main_installers": ["가짜본기사"]}, "CONSTRUCTION", "2026-12-21", False),  # 시공을 안 끝낸 집
    ({"main_installers": ["가짜본기사"], "main_installers_until": "2026-12-20"}, "COMPLETED", "2026-12-21", False),  # 접수 뒤 새 시공일
    ({"main_installers": ["가짜본기사"]}, "COMPLETED", "", False),
])
def test_server_marks_main_done_without_attempt_record(shipment, stage, day, expected) -> None:
    from foms.services.cs.completion_feed import main_done

    assert main_done({"shipment": shipment, "workflow": {"stage": stage}}, day) is expected
