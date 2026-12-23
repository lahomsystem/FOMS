"""창이나 팝업이 열린 동안 + 단추(.foms-shell-fab)를 숨긴다(2026-09-24 사용자 제보: 실측 필터의 날짜 칸을 가림).

+ 단추의 z-index(1050)가 Bootstrap offcanvas(1045)보다 높아서, 스크립트가 html 에 표시를 달고 CSS 가 숨긴다.
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BUILT_SCRIPT = ROOT / "static/dist/overlay-fab.js"
PAGE = "<div id='sheet' class='offcanvas'></div><div id='popup' class='modal'></div>"
MARKED = "() => document.documentElement.classList.contains('foms-overlay-open')"
FIRE = """([id, event, shown]) => {
  const box = document.getElementById(id);
  box.classList.toggle('show', shown);
  box.dispatchEvent(new Event(event, { bubbles: true }));
}"""


@pytest.fixture
def page():
    sync_api = pytest.importorskip("playwright.sync_api")
    if not BUILT_SCRIPT.is_file():
        pytest.skip("화면 코드를 아직 빌드하지 않음: python tools/ops/build_frontend.py")
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except sync_api.Error as exc:  # 주 CI 에는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        page = browser.new_page()
        page.set_content(PAGE)
        page.add_script_tag(content=BUILT_SCRIPT.read_text(encoding="utf-8"), type="module")
        yield page
        browser.close()


def test_mark_follows_overlays(page):
    assert not page.evaluate(MARKED)
    page.evaluate(FIRE, ["sheet", "show.bs.offcanvas", True])
    assert page.evaluate(MARKED)
    page.evaluate(FIRE, ["popup", "show.bs.modal", True])
    page.evaluate(FIRE, ["sheet", "hidden.bs.offcanvas", False])
    assert page.evaluate(MARKED), "팝업이 아직 열려 있다"
    page.evaluate(FIRE, ["popup", "hidden.bs.modal", False])
    assert not page.evaluate(MARKED)


def test_mark_clears_when_screen_swap_removes_open_overlay(page):
    page.evaluate(FIRE, ["sheet", "show.bs.offcanvas", True])
    assert page.evaluate(MARKED)
    page.evaluate("document.getElementById('sheet').remove()")
    page.evaluate("document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'))")
    assert not page.evaluate(MARKED)


def test_shell_css_hides_fab_while_overlay_open():
    css = (ROOT / "static/css/foundation/foms-shell.css").read_text(encoding="utf-8")
    assert "html.foms-overlay-open body.erp-mobile-v2-layout .foms-shell-fab" in css
