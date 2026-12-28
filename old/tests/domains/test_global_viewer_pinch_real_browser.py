"""사진 크게 보기 창(GlobalImageViewer)의 두 손가락 핀치를 진짜 크롬에서 잰다(2026-12-18).

사장님 원문: "시공사진 모달로 이미지 띄어서 줌인 줌아웃이 잔 안돼 핀치로"
원인: 핀치 중 손가락이 움직일 때마다 위치를 잘라내(clampPan) 사진이 손가락 밑이 아니라 가운데로 미끄러졌다
(1배에서 한쪽을 3배로 키우면 손가락 밑 점이 164px 어긋남 · 두 손가락을 함께 옮겨도 사진이 안 따라옴).
폰에서 실제로 도는 것은 templates/partials/shared/layout_scripts.html 의 인라인 스크립트라 그 글을 그대로 싣는다.
주 CI 에는 브라우저가 없어 건너뛴다.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

import pytest

Image = pytest.importorskip("PIL.Image")
sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]
LAYOUT = ROOT / "templates/partials/shared/layout_scripts.html"


def _page_html() -> str:
    text = LAYOUT.read_text(encoding="utf-8")
    markup = re.search(r'<div id="global-image-viewer".*?<div id="global-viewer-footer"></div>\s*</div>', text, re.S)
    style = re.search(r"<style>(?:(?!</style>).)*Global Immersive Image Viewer Styles.*?</style>", text, re.S)
    script = re.search(r"<script>\s*// Global Immersive Image Viewer Logic.*?</script>", text, re.S)
    assert markup and style and script, "뷰어 마크업 · 스타일 · 스크립트를 못 찾음"
    for part in (markup, style, script):
        assert "{{" not in part.group(0) and "{%" not in part.group(0), "Jinja 가 섞여 그대로 실을 수 없음"
    return ('<!doctype html><html><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
            + style.group(0) + "</head><body>" + markup.group(0) + script.group(0) + "</body></html>")


def _portrait_jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (1440, 1920), (180, 170, 160)).save(buf, "JPEG", quality=80)
    return buf.getvalue()


@pytest.fixture(scope="module")
def viewer():
    html, photo = _page_html(), _portrait_jpeg()
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # 브라우저가 깔리지 않은 곳(주 CI)
            pytest.skip(f"크롬 없음: {exc}")
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
        pg = ctx.new_page()

        def _serve(route):
            if route.request.url.endswith("/index.html"):
                return route.fulfill(body=html, content_type="text/html")
            if "/photo.jpg" in route.request.url:
                return route.fulfill(body=photo, content_type="image/jpeg")
            return route.fulfill(status=404, body="")

        pg.route("http://probe.local/**", _serve)
        pg.goto("http://probe.local/index.html")
        pg.cdp = ctx.new_cdp_session(pg)
        yield pg
        browser.close()


def _open(pg) -> dict:
    pg.evaluate("GlobalImageViewer.open([{view_url: 'http://probe.local/photo.jpg', filename: 'a.jpg'}], 0)")
    pg.wait_for_function("() => { const im = document.getElementById('global-viewer-image'); return im && im.complete && im.naturalWidth > 0; }")
    pg.wait_for_timeout(300)
    return _rect(pg)


def _rect(pg) -> dict:
    return pg.evaluate("""() => { const r = document.getElementById('global-viewer-image').getBoundingClientRect();
      return {l: r.left, t: r.top, w: r.width, h: r.height}; }""")


def _pinch(pg, c0, d0, c1, d1, steps: int = 20) -> None:
    def pts(c, d):
        return [{"x": c[0] - d / 2, "y": c[1], "id": 0}, {"x": c[0] + d / 2, "y": c[1], "id": 1}]
    pg.cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": pts(c0, d0)})
    for k in range(1, steps + 1):
        a = k / steps
        c = (c0[0] + (c1[0] - c0[0]) * a, c0[1] + (c1[1] - c0[1]) * a)
        pg.cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": pts(c, d0 + (d1 - d0) * a)})
        pg.wait_for_timeout(16)


def _release(pg) -> None:
    pg.cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    pg.wait_for_timeout(350)


def _drift(before: dict, after: dict, focal) -> float:
    """핀치 전 손가락 밑에 있던 사진 점이 지금 화면 어디에 있는지 — 손가락에서 몇 px 떨어졌나."""
    u = (focal[0] - before["l"]) / before["w"]
    v = (focal[1] - before["t"]) / before["h"]
    x, y = after["l"] + u * after["w"], after["t"] + v * after["h"]
    return ((x - focal[0]) ** 2 + (y - focal[1]) ** 2) ** 0.5


@pytest.mark.parametrize("focal", [(110, 300), (60, 422), (195, 422)], ids=["upper-left", "left-edge", "center"])
def test_pinch_zoom_keeps_point_under_fingers(viewer, focal) -> None:
    before = _open(viewer)
    _pinch(viewer, focal, 60, focal, 180)  # 1배 → 3배
    mid = _rect(viewer)
    _release(viewer)
    after = _rect(viewer)
    viewer.evaluate("GlobalImageViewer.close()")
    assert abs(mid["w"] / before["w"] - 3) < 0.05
    # 고치기 전: upper-left 164px · left-edge 46px 어긋남. 손가락을 떼고 끝에 붙여도 이 세 곳은 안 움직인다.
    assert _drift(before, mid, focal) < 3, _drift(before, mid, focal)
    assert _drift(before, after, focal) < 3, _drift(before, after, focal)


def test_two_finger_drag_moves_zoomed_photo(viewer) -> None:
    before = _open(viewer)
    _pinch(viewer, (195, 422), 60, (195, 422), 120)  # 2배
    _release(viewer)
    zoomed = _rect(viewer)
    _pinch(viewer, (195, 422), 120, (295, 422), 120)  # 벌린 채로 오른쪽으로 100px
    moved = _rect(viewer)
    _release(viewer)
    viewer.evaluate("GlobalImageViewer.close()")
    assert abs(zoomed["w"] / before["w"] - 2) < 0.05
    # 고치기 전: 0px(배율만 보고 가운데점 이동은 버림)
    assert abs((moved["l"] - zoomed["l"]) - 100) < 3, moved["l"] - zoomed["l"]
