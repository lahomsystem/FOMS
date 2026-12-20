"""스크롤 멈춤 기록기(scroll-stuck-probe.js)가 진짜 멈춤만 보내는지 — 실제 브라우저 손가락 밀기로 잰다.

사장님 2026-12-20 '출고 화면 기록도 정리해': 운영 기록 4건이 멈춤이 아니었다(열린 출고 창 위에서 쓸어내림 ·
화면이 바뀌는 중). 창이 닫혔는데 잠금 표시만 남은 멈춤(12-19 시공 화면 foms-cgate-open)은 계속 보내야 한다.
크롬이 없으면 건너뛴다.
"""
from __future__ import annotations

from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "static/js/foms/scroll-stuck-probe.js"
URL = "http://probe.test/page"

PAGE = """<!doctype html><html><head><meta name="viewport" content="width=390">
<style>
  html.lock, body.lock { overflow: hidden; }
  .row { height: 120px; border-bottom: 1px solid #ccc; }
  #nav { position: fixed; left: 0; right: 0; bottom: 0; height: 80px; background: #eee; }
  #sheet { position: fixed; left: 0; right: 0; bottom: 0; height: 300px; background: #fff; }
  #sheet.closed { transform: translateY(110%); visibility: hidden; }
</style></head><body>
<div id="list">""" + "".join(f'<div class="row" id="r{i}">줄 {i}</div>' for i in range(30)) + """</div>
<nav id="nav">탭</nav>
<section id="sheet" role="dialog" aria-modal="true" class="closed">창</section>
</body></html>"""

BEACON = "window.__sent = []; navigator.sendBeacon = function (u, b) { b.text().then(t => window.__sent.push(JSON.parse(t))); return true; };"


def _swipe(page, x: int, y0: int, y1: int) -> None:
    cdp = page.context.new_cdp_session(page)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y0}]})
    steps = 8
    for i in range(1, steps + 1):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y0 + (y1 - y0) * i / steps}]})
        page.wait_for_timeout(16)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(700)


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"chromium 없음: {exc}")
        yield b
        b.close()


def _sent_after(browser, setup_js: str, start_y: int = 400, after_js: str = "", scroll_y: int = 300) -> list:
    ctx = browser.new_context(viewport={"width": 390, "height": 700}, has_touch=True, is_mobile=True)
    try:
        ctx.route(URL, lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE))
        ctx.add_init_script(BEACON)
        page = ctx.new_page()
        page.goto(URL)
        page.evaluate(f"window.scrollTo(0, {scroll_y})")
        page.evaluate(setup_js)
        page.add_script_tag(content=PROBE.read_text(encoding="utf-8"))
        if after_js:
            page.evaluate(f"document.addEventListener('touchend', () => {{ {after_js} }}, {{ once: true }})")
        _swipe(page, 200, start_y, start_y - 250)
        return page.evaluate("window.__sent")
    finally:
        ctx.close()


LEFT_LOCK = "document.documentElement.classList.add('lock'); document.body.classList.add('lock', 'foms-cgate-open');"


def test_free_page_scrolls_so_nothing_sent(browser) -> None:
    assert _sent_after(browser, "") == []  # 대조군: 잠금이 없으면 화면이 움직이니 보낼 것이 없다


def test_lock_left_behind_with_sheet_closed_is_sent(browser) -> None:
    sent = _sent_after(browser, LEFT_LOCK)
    assert len(sent) == 1 and sent[0]["metric"] == "STUCK"
    assert "foms-cgate-open" in sent[0]["stuck"]["body"] and sent[0]["stuck"]["ov"] == []  # 닫힌 창은 열린 창으로 안 센다


def test_open_sheet_keeps_page_locked_on_purpose_not_sent(browser) -> None:
    assert _sent_after(browser, LEFT_LOCK + "document.getElementById('sheet').classList.remove('closed');", start_y=200) == []


def test_swipe_from_fixed_bottom_bar_not_sent(browser) -> None:
    assert _sent_after(browser, LEFT_LOCK, start_y=660) == []


def test_page_emptied_right_after_swipe_not_sent(browser) -> None:
    # 운영 기록(12-20 06:37 · 08:22)처럼 맨 위에서 아래로 밀었는데, 손을 뗀 사이 화면이 바뀌어 내릴 것이 없어졌다.
    assert _sent_after(browser, LEFT_LOCK, after_js="document.getElementById('list').remove();", scroll_y=0) == []
    assert len(_sent_after(browser, LEFT_LOCK, scroll_y=0)) == 1  # 대조군: 화면이 그대로면 보낸다
