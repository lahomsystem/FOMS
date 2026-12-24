"""공지 사진 창 · 생산 도면 크게 보기의 두 손가락 핀치를 진짜 크롬에서 잰다(2026-12-18).

사진 크게 보기 창(GlobalImageViewer)과 같은 결함: 핀치 중 손가락이 움직일 때마다 위치를 잘라내
사진이 손가락 밑이 아니라 가운데로 미끄러졌다(고치기 전: 공지 146px · 생산 가로 도면 247px 어긋남,
두 손가락을 함께 옮겨도 그림이 안 따라옴). 저장소의 실제 JS · CSS 를 그대로 싣는다. 주 CI 에는 브라우저가 없어 건너뛴다.
"""
from __future__ import annotations

import io
from pathlib import Path

import pytest

Image = pytest.importorskip("PIL.Image")
sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]

_NOTICE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="stylesheet" href="/static/css/components/foms-notice.css"></head><body>
<div class="foms-notice-gallery"><div class="foms-notice-gallery__backdrop"></div>
<div class="foms-notice-gallery__stage" id="stage"><img class="foms-notice-gallery__img" id="img" draggable="false"></div></div>
<script src="/static/js/foms/foms-notice-gallery-zoom.js"></script>
<script>FomsNoticeGalleryZoom.attach({stage: document.getElementById('stage'), img: document.getElementById('img')});</script>
</body></html>"""

_PARTS = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>body{margin:0} .pp-vtop{height:60px;flex:none}</style>
<link rel="stylesheet" href="/static/css/contexts/production/parts.css"></head><body><div data-foms-prod-home>
<div class="pp-view" data-pp-viewer><header class="pp-vtop">도면</header>
<button type="button" class="pp-vimg" data-pp-v-zoom id="stage"><img data-pp-v-img id="img" alt=""></button>
<div class="pp-vbot"><button data-pp-v-big>크게</button></div></div></div>
<script src="/static/js/production/foms-production-parts-zoom.js"></script></body></html>"""


def _jpeg(w: int, h: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (200, 190, 180)).save(buf, "JPEG", quality=80)
    return buf.getvalue()


def _open_page(p, html: str, photo: bytes, vw: int, vh: int, mobile: bool):
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2, is_mobile=mobile, has_touch=True)
    pg = ctx.new_page()

    def _serve(route):
        url = route.request.url
        if url.endswith("/index.html"):
            return route.fulfill(body=html, content_type="text/html")
        if url.endswith("/photo.jpg"):
            return route.fulfill(body=photo, content_type="image/jpeg")
        if "/static/" in url:
            rel = url.split("http://probe.local/", 1)[1]
            kind = "text/css" if rel.endswith(".css") else "application/javascript"
            return route.fulfill(body=(ROOT / rel).read_text(encoding="utf-8"), content_type=kind)
        return route.fulfill(status=404, body="")

    pg.route("http://probe.local/**", _serve)
    pg.goto("http://probe.local/index.html")
    pg.evaluate("document.getElementById('img').setAttribute('src', 'http://probe.local/photo.jpg')")
    pg.wait_for_function("() => { const im = document.getElementById('img'); return im.complete && im.naturalWidth > 0; }")
    pg.wait_for_timeout(200)
    pg.cdp = ctx.new_cdp_session(pg)
    return browser, pg


@pytest.fixture(params=["notice-phone", "parts-tablet"])
def screen(request):
    with sync_api.sync_playwright() as p:
        try:
            if request.param == "notice-phone":
                browser, pg = _open_page(p, _NOTICE, _jpeg(1440, 1920), 390, 844, True)
            else:  # 공장 태블릿 · 가로 도면
                browser, pg = _open_page(p, _PARTS, _jpeg(1920, 1357), 1280, 800, False)
        except Exception as exc:  # 브라우저가 깔리지 않은 곳(주 CI)
            pytest.skip(f"크롬 없음: {exc}")
        yield pg
        browser.close()


def _rect(pg) -> dict:
    return pg.evaluate("""() => { const r = document.getElementById('img').getBoundingClientRect();
      return {l: r.left, t: r.top, w: r.width, h: r.height}; }""")


def _touch(pg, kind: str, pts) -> None:
    pg.cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})


def _pinch(pg, c0, d0, c1, d1, steps: int = 20, release: bool = True) -> None:
    def pts(c, d):
        return [(c[0] - d / 2, c[1]), (c[0] + d / 2, c[1])]
    _touch(pg, "touchStart", pts(c0, d0))
    for k in range(1, steps + 1):
        a = k / steps
        _touch(pg, "touchMove", pts((c0[0] + (c1[0] - c0[0]) * a, c0[1] + (c1[1] - c0[1]) * a), d0 + (d1 - d0) * a))
        pg.wait_for_timeout(16)
    if release:
        _touch(pg, "touchEnd", [])
        pg.wait_for_timeout(350)


def _drift(before: dict, after: dict, focal) -> float:
    u = (focal[0] - before["l"]) / before["w"]
    v = (focal[1] - before["t"]) / before["h"]
    x, y = after["l"] + u * after["w"], after["t"] + v * after["h"]
    return ((x - focal[0]) ** 2 + (y - focal[1]) ** 2) ** 0.5


def test_pinch_on_one_side_keeps_point_under_fingers(screen) -> None:
    before = _rect(screen)
    focal = (before["l"] + before["w"] * 0.28, before["t"] + before["h"] * 0.36)  # 사진 왼쪽 위 쪽
    _pinch(screen, focal, 60, focal, 180)  # 1배 → 3배
    after = _rect(screen)
    assert abs(after["w"] / before["w"] - 3) < 0.05
    # 고치기 전: 공지 146px · 생산 도면 247px
    assert _drift(before, after, focal) < 3, _drift(before, after, focal)


def test_two_finger_drag_moves_zoomed_picture(screen) -> None:
    before = _rect(screen)
    c = (before["l"] + before["w"] / 2, before["t"] + before["h"] / 2)
    _pinch(screen, c, 60, c, 120)  # 2배
    zoomed = _rect(screen)
    _pinch(screen, c, 120, (c[0] + 100, c[1]), 120, release=False)  # 벌린 채로 오른쪽으로 100px
    moved = _rect(screen)
    assert abs(zoomed["w"] / before["w"] - 2) < 0.05
    # 고치기 전: 0px(배율만 보고 가운데점 이동은 버림)
    assert abs((moved["l"] - zoomed["l"]) - 100) < 3, moved["l"] - zoomed["l"]
