"""시공을 끝낸 뒤 AS 접수된 주문도 완료 탭에서 시공 사진이 보여야 한다(2026-12-18 사장님 핫픽스).

사장님 원문: "조선영은 AS 항목만 표기 돼. 이 같은 경우는 원래 완료 시공 사진도 보여 줘야지".
주문 6510 은 12-17 시공을 끝내고(사진 9장 · 사인) AS 접수가 됐는데, 화면이 상태만 보고 AS 칸에만 넣었다.
2026-12-21 사장님 "AS, 재시공 등 완전 완료가 아닌 건 별도 탭으로" + 질문 창 "관리자 · PC 에서도 빼" —
AS 접수 집은 어느 화면에서도 완료(끝남) 칸에 넣지 않고, AS 칸에서 고르면 완료 시각(completed_at)이 있을 때
AS 사진 아래에 시공 사진도 그린다. 시공 전에 접수된 AS(완료 시각 없음)는 시공 사진 칸이 없다(대조군).
진짜 크롬 시험은 브라우저가 없는 주 CI 에서 건너뛴다.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/cs"
SCRIPTS = ["completion-cards.js", "completion-as-visit.js", "completion-day-rows.js", "completion-desk.js", "completion-viewer.js", "completion-remake.js", "completion-feed.js"]


def test_feed_counts_finished_construction_before_as_as_done() -> None:
    src = (JS / "completion-feed.js").read_text(encoding="utf-8")
    assert "function mainFinished(o) { return ns.hasMain(o); }" in src  # 12-22: 시공 뒤 AS 접수 집도 본 시공일 줄(끝남 숫자는 isDone 만)
    assert "function isDone(o) { return !!DONE[o.status] && !o.remake; }" in src
    assert len(src.splitlines()) <= 300


def _photo(i: int, cat: str) -> dict:
    url = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='8' height='8'/>"
    return {"id": i, "filename": f"p{i}.jpg", "file_type": "image", "category": cat,
            "uploader_side": None if cat == "construction" else "installer", "view_url": url, "small_url": url, "download_url": url}


def _payload() -> dict:
    base = {"workers": ["기사"], "worker_count": 1, "manager_name": "영업", "items_label": "붙박이장", "product_summary": "붙박이장",
            "address": "", "phone": "", "remaining_summary": "", "as_content_text": "문짝 수평", "signature": None, "as_visit_date": ""}
    orders = [
        dict(base, id=6510, status="AS_RECEIVED", customer_name="시공뒤AS", construction_iso="2026-12-17", completed_at="2026-12-17 18:25",
             this_week=True, as_visit_date="2026-12-18", construction_photos=[_photo(i, "construction") for i in range(1, 10)], photo_count=9, as_photo_count=0),
        dict(base, id=6300, status="AS_RECEIVED", customer_name="시공전AS", construction_iso="2026-12-10", completed_at="",
             this_week=False, as_visit_date="2026-12-20", construction_photos=[_photo(30, "as")], photo_count=0, as_photo_count=1),
        # 대조군(12-21 사장님 "그날 방문한 AS 만"): 방문일이 안 잡힌 AS 는 완료 탭 AS 칸에 없다(AS 탭에서만 본다)
        dict(base, id=6400, status="AS_RECEIVED", customer_name="날짜미정AS", construction_iso="2026-12-11", completed_at="",
             this_week=False, construction_photos=[], photo_count=0, as_photo_count=0),
    ]
    return {"success": True, "orders": orders, "as_visits": [],
            "data": {"view": "boss", "today": "2026-12-18", "week": {"total": 1, "done": 0, "as": 1, "left": 0, "label": ""},
                     "options": {"workers": [], "managers": []}}}


_HTML = """<!doctype html><html><head><meta charset="utf-8"></head><body>
<div class="erp-completion foms-cmp" data-completion-view="boss" data-can-finance="false" data-can-upload="false">
<div class="foms-cmp-desk"><div data-cmp-desk-days></div><input type="search" data-cmp-search>
<section data-cmp-queue></section><section data-cmp-detail></section><section data-cmp-asbox></section></div>
<div class="foms-cmp-phone"><div data-cmp-tabs></div><section data-cmp-ring></section><div id="erp-completion-list"></div><button data-cmp-more hidden></button></div>
</div>""" + "".join(f'<script src="/static/js/cs/{n}"></script>' for n in SCRIPTS) + "</body></html>"


def test_as_after_done_shows_construction_photos_in_real_browser() -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    payload = json.dumps(_payload(), ensure_ascii=False)

    def handle(route):
        url = route.request.url
        if "/api/orders/completion" in url:
            return route.fulfill(status=200, content_type="application/json", body=payload)
        if "/static/js/cs/" in url:
            name = url.split("/static/js/cs/", 1)[1].split("?")[0]
            return route.fulfill(status=200, content_type="application/javascript", body=(JS / name).read_bytes())
        return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=_HTML)

    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", handle)
        page.goto("http://qa.local/page")
        page.wait_for_selector("[data-cmp-asbox] [data-cmp-pick]")
        queue_ids = page.eval_on_selector_all("[data-cmp-queue] [data-cmp-pick]", "els => els.map(e => e.dataset.cmpPick)")
        as_ids = page.eval_on_selector_all("[data-cmp-asbox] [data-cmp-pick]", "els => els.map(e => e.dataset.cmpPick)")
        assert "6510" in queue_ids and "6300" not in queue_ids  # 12-22: 시공 뒤 AS 접수 집은 본 시공일 줄로 보인다. 시공 전 AS(대조군)는 없다
        assert as_ids == ["6510", "6300"]  # 이번 주 방문 건만(6400 은 접수한 날이 없는 대조군이라 빠진다)

        page.click("[data-cmp-asbox] [data-cmp-pick='6510']")
        detail = page.inner_text("[data-cmp-detail]")
        assert "AS 사진 0장" in detail and "문짝 수평" in detail and "시공 사진 9장" in detail
        assert page.locator("[data-cmp-detail] .foms-cmp-thumb[data-kind='construction']").count() == 9
        assert "is-as" in (page.get_attribute("[data-cmp-detail]", "class") or "")

        page.click("[data-cmp-asbox] [data-cmp-pick='6300']")  # 대조군: 시공 전 AS 는 시공 사진 칸이 없다
        assert "시공 사진" not in page.inner_text("[data-cmp-detail]")

        phone_done = page.eval_on_selector_all("#erp-completion-list .is-done-top [data-cmp-view]", "els => els.map(e => e.dataset.cmpView + ':' + e.dataset.kind)")
        assert phone_done == ["6510:construction"]  # 관리자 폰 완료에도 본 시공일 줄(시공 사진)로 보인다(12-22)
        assert errors == []
        browser.close()
