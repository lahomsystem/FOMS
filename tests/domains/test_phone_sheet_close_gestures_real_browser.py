"""폰 창이 닫히지 않아 화면이 멈춘 듯 보이던 두 곳(사장님 2026-12-20 '둘 다 고쳐').

질문 원문: "폰 화면을 둘러보다 기사님이 멈췄다고 느끼실 만한 것 두 가지를 찾았습니다. 하나는 완료 화면에서 큰 사진을
띄운 채 '뒤로'를 누르면 아래 창이 먼저 닫히는 것, 다른 하나는 출고 창을 아래로 끌어도 닫히지 않는 것입니다."

1) 시공 완료 탭 사진 창 → 사진을 눌러 크게 보기 → 폰 '뒤로'. 전에는 아래 사진 창이 먼저 닫히고 큰 사진만 남아
   화면이 안 밀렸다(completion-viewer.js). 이제 첫 '뒤로'는 큰 사진만, 두 번째 '뒤로'는 사진 창을 닫는다.
2) 출고 하루 표 → 줄을 눌러 세부 창 → 아래로 끌기. 전에는 끄는 손짓을 받는 곳이 없어 그대로였다(phone-ship-sheet.js).
   이제 90 넘게 끌면 닫히고, 조금 끌면 제자리, 창 안을 내려 둔 채 끌면 창 안만 움직인다.

로컬 준비물 서버(tools/qa/fixtures/phone_sheets.py)를 띄워 진짜 크롬에서 손가락으로 잰다. 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import struct
import zlib

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

OPEN = """() => [...document.querySelectorAll('#global-image-viewer, .foms-cmp-viewer, section.ship-ph-drw')]
  .filter(e => { const cs = getComputedStyle(e); return e.getClientRects().length && cs.display !== 'none'
    && cs.visibility !== 'hidden' && e.getAttribute('aria-hidden') !== 'true'; })
  .map(e => e.id || e.className.split(' ').find(c => c === 'foms-cmp-viewer' || c === 'ship-ph-drw'))"""


def _png() -> bytes:
    w, h = 60, 80
    rows = b"".join(b"\x00" + b"".join(bytes([x * 4 % 256, y * 3 % 256, 180]) for x in range(w)) for y in range(h))

    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def _drag(cdp, page, x: int, y0: int, dy: int) -> None:
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y0}]})
    for i in range(1, 11):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y0 + dy * i / 10}]})
        page.wait_for_timeout(16)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(700)


def _page_scrolls(cdp, page) -> bool:
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(150)
    _drag(cdp, page, 200, 450, -330)
    return page.evaluate("scrollY") > 20


@pytest.fixture(scope="module")
def phone():
    pytest.importorskip("tools.qa.mockup_compare")  # 화면 시험 도구가 없는 가지(운영 승격 가지)에서는 건너뛴다 — fixtures 폴더만 넘어가도 속지 않게 실제로 쓰는 모듈로 잰다
    from tools.qa import mockup_extract as mx
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    png = _png()
    with sync_api.sync_playwright() as pw:
        try:
            ctx = mx.make_context(pw, "phone")
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("phone_sheets").start()
        try:
            ctx.route(OUTSIDE, _outside)
            fake = lambda route: route.fulfill(status=200, body=png, headers={"content-type": "image/png"})  # noqa: E731
            ctx.route("**/api/files/view/**", fake)
            ctx.route("**/api/files/thumb/**", fake)
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            login(page, srv.base_url, *srv.login_for("installer"))
            page.set_viewport_size({"width": 390, "height": 600})
            yield page, ctx.new_cdp_session(page), srv.base_url, errors
        finally:
            srv.stop()
            ctx.close()


def test_back_closes_big_photo_before_photo_sheet(phone) -> None:
    page, cdp, base, errors = phone
    page.goto(base + "/erp/completion")
    page.wait_for_load_state("networkidle")
    page.locator(".foms-cmp-row").locator("visible=true").first.tap()
    page.wait_for_timeout(900)
    page.locator(".foms-cmp-viewer__frame img").locator("visible=true").first.tap()
    page.wait_for_timeout(900)
    assert page.evaluate(OPEN) == ["global-image-viewer", "foms-cmp-viewer"]

    page.go_back()
    page.wait_for_timeout(1200)
    assert page.evaluate(OPEN) == ["foms-cmp-viewer"], "첫 '뒤로'는 큰 사진만 닫아야 한다"
    assert "/erp/completion" in page.url

    page.go_back()
    page.wait_for_timeout(1200)
    assert page.evaluate(OPEN) == [], "두 번째 '뒤로'는 사진 창을 닫아야 한다"
    assert "/erp/completion" in page.url
    assert _page_scrolls(cdp, page), "창을 다 닫은 뒤 화면이 밀려야 한다"
    assert not errors


def _open_ship_sheet(page, base: str) -> None:
    page.goto(base + "/erp/shipment?date=2026-12-24")
    page.wait_for_load_state("networkidle")
    page.locator('[data-ship-ph-row]:has-text("잠금손님10")').locator("visible=true").first.tap()
    page.wait_for_timeout(1200)
    assert page.evaluate(OPEN) == ["ship-ph-drw"]


def test_ship_sheet_drag_down_closes_and_page_scrolls(phone) -> None:
    page, cdp, base, errors = phone
    _open_ship_sheet(page, base)
    box = page.locator("section.ship-ph-drw").bounding_box()
    _drag(cdp, page, 195, int(box["y"] + 12), 260)
    assert page.evaluate(OPEN) == [], "아래로 끌면 출고 창이 닫혀야 한다"
    assert "ship-ph-lock" not in page.evaluate("document.documentElement.className")
    assert _page_scrolls(cdp, page)
    assert not errors


def test_ship_sheet_short_drag_stays_open(phone) -> None:
    page, cdp, base, _ = phone
    _open_ship_sheet(page, base)
    box = page.locator("section.ship-ph-drw").bounding_box()
    _drag(cdp, page, 195, int(box["y"] + 12), 40)
    assert page.evaluate(OPEN) == ["ship-ph-drw"], "조금 끌면 제자리로 돌아와야 한다"


def test_ship_sheet_drag_when_inside_scrolled_scrolls_inside(phone) -> None:
    page, cdp, base, _ = phone
    _open_ship_sheet(page, base)
    room = page.evaluate("(() => { const s = document.querySelector('.ship-ph-sheet__scroll'); s.scrollTop = 120;"
                         " return s.scrollTop; })()")
    if room < 10:
        pytest.skip("창 안이 넘치지 않는다")
    _drag(cdp, page, 200, 300, 260)
    assert page.evaluate(OPEN) == ["ship-ph-drw"], "창 안을 내려 둔 채 끌면 창 안만 움직여야 한다"
    assert page.evaluate("document.querySelector('.ship-ph-sheet__scroll').scrollTop") < room
