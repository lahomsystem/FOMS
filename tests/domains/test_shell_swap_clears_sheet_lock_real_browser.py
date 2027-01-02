"""창이 열린 채로 화면을 갈아 끼우면 화면 잠금이 남아 스크롤이 멈추던 문제(2026-12-19 사장님 신고).

사장님 원문: "지금 김원광으로 로그인 했는데. 이 화면에서 프리즈 돼 스크롤이안돼. 날짜이동은 되는데 마찬가지로 스크롤은 안돼"
· "이것저것 만지다 갑자기 프리즈됐어. 이렇게 멈춘적이 예전에도있었어".

원인: 완료 준비 · 재시공 접수 같은 우리 창은 열 때 body/html 에 잠금 표시(foms-cgate-open · fld-rm-lock …)를 단다.
창이 열린 채로 아래 탭을 누르거나 폰의 '뒤로'를 하면 셸(erp-shell.js)이 가운데(#main-content)만 갈아 끼우는데,
Bootstrap 창의 잠금만 풀고 우리 창의 잠금 표시는 그대로 두었다. 창은 사라졌는데 잠금만 남아 어느 탭에서도 스크롤이
안 되고, 새 버전 자동 새로 고침도 "창이 열려 있다"고 여겨 멈췄다. 앱을 껐다 켜야만 풀렸다.

로컬 준비물 서버(파일 SQLite)를 띄워 진짜 크롬에서 손가락 밀기로 잰다. 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import time

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

LOCKS = "() => [document.documentElement.className, document.body.className].join(' ')"
GATE_BUTTON = '.fld-card [data-action="openCompleteGate"]'
#: 시공 기사가 오가는 화면을 모두 새 코드로 켠 모양.
NEW_CODE = {"FOMS_NEW_AREAS": "frame,construction_home,construction_work,remake,ship_board,ship_assign,as_installer"}


def _swipe_up(cdp, page) -> int:
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(150)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": 200, "y": 420}]})
    for i in range(1, 13):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": 200, "y": 420 - 25 * i}]})
        page.wait_for_timeout(16)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(600)
    return int(page.evaluate("scrollY"))


# 가운데를 갈아 끼운 횟수. 갈아 끼운 화면의 스크립트는 그 뒤에 따로 받는다.
COUNT_SWAPS = """
window.__swapCount = 0;
document.addEventListener('foms:erp-shell-fragment-swapped', () => { window.__swapCount += 1; });
"""


class _ScriptWatch:
    """아직 받는 중인 스크립트를 센다."""

    def __init__(self, page) -> None:
        self.pending: set = set()
        self.last_change = time.monotonic()
        page.on("request", self._start)
        page.on("requestfinished", self._end)
        page.on("requestfailed", self._end)

    def _start(self, request) -> None:
        if request.resource_type == "script":
            self.pending.add(request)
            self.last_change = time.monotonic()

    def _end(self, request) -> None:
        if request in self.pending:
            self.pending.discard(request)
            self.last_change = time.monotonic()


def _swap(page, scripts: _ScriptWatch, move) -> None:
    """화면을 옮기고, 갈아 끼우기가 끝나 스크립트를 다 받을 때까지 기다린다.

    스크립트를 받는 도중에 또 옮기면 받기가 끊겨 '못 받았다'는 오류(shipment-entry.js)가 난다. 느린 PC 에서는
    시간을 정해 두고 기다리면 모자라서, 받는 중인 것이 없고 0.5초 동안 새로 받기 시작한 것도 없을 때까지 본다.
    """
    before = page.evaluate("window.__swapCount")
    move()
    page.wait_for_function("(n) => window.__swapCount > n", arg=before, timeout=60_000)
    scripts.last_change = time.monotonic()
    deadline = time.monotonic() + 60
    while scripts.pending or time.monotonic() - scripts.last_change < 0.5:
        assert time.monotonic() < deadline, f"스크립트를 60초 안에 다 받지 못함: {[r.url for r in scripts.pending]}"
        page.wait_for_timeout(50)
    page.wait_for_function("() => !window.__fomsShipmentBundlePromise", timeout=60_000)


def _tap_tab(page, label: str) -> None:
    page.evaluate(
        "(t) => [...document.querySelectorAll('.erp-mobile-bottom-nav a')].find(a => a.innerText.trim() === t).click()",
        label,
    )


@pytest.mark.parametrize("env", [{}, NEW_CODE], ids=["옛 코드", "새 코드"])
def test_tab_swap_with_sheet_open_keeps_page_scrollable(env: dict[str, str]) -> None:
    pytest.importorskip("tools.qa.mockup_compare")  # 화면 시험 도구가 없는 가지(운영 승격 가지)에서는 건너뛴다 — fixtures 폴더만 넘어가도 속지 않게 실제로 쓰는 모듈로 잰다
    from tools.qa import mockup_extract as mx
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    with sync_api.sync_playwright() as pw:
        try:
            ctx = mx.make_context(pw, "phone")
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("installer_dayoff", env=env).start()
        try:
            page = ctx.new_page()
            ctx.route(OUTSIDE, _outside)
            page.add_init_script(COUNT_SWAPS)
            scripts = _ScriptWatch(page)
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            login(page, srv.base_url, *srv.login_for("installer"))
            page.set_viewport_size({"width": 390, "height": 500})  # 카드 한 장으로도 화면이 넘치게
            page.goto(srv.base_url + "/erp/construction/dashboard?date=2026-12-24")
            page.wait_for_load_state("networkidle")
            cdp = ctx.new_cdp_session(page)
            assert _swipe_up(cdp, page) > 100, "대조군: 창을 열기 전에는 손가락으로 밀면 내려가야 한다"

            # 완료 준비 창을 연 채로 출고 탭 → 다시 시공 탭(가운데만 갈아 끼움)
            # [시공 시작]을 누르면 화면을 다시 연다. 단추는 글이 오자마자 보이지만 스크립트가 아직 안 돌았으면 눌러도 아무 일이
            # 없으므로, 다 열릴 때까지 기다린 뒤에 완료 준비를 누른다.
            page.on("dialog", lambda asked: asked.accept())
            with page.expect_navigation(wait_until="load", timeout=60_000):
                page.click('.fld-card [data-action="startConstruction"]')
            page.wait_for_load_state("networkidle")
            page.click(GATE_BUTTON, timeout=60_000)
            page.wait_for_function(f"() => ({LOCKS})().includes('foms-cgate-open')", timeout=60_000)
            _swap(page, scripts, lambda: _tap_tab(page, "출고"))
            _swap(page, scripts, lambda: _tap_tab(page, "시공"))
            assert "/erp/construction/dashboard" in page.url
            assert "foms-cgate-open" not in page.evaluate(LOCKS)
            assert _swipe_up(cdp, page) > 20, "창이 사라졌으면 화면도 다시 밀려야 한다"

            # 재시공 접수 창(body.fld-rm-lock)을 연 채로 폰 '뒤로'
            page.evaluate("document.body.classList.add('fld-rm-lock')")  # 창 여는 코드와 같은 표시
            _swap(page, scripts, page.go_back)
            assert "fld-rm-lock" not in page.evaluate(LOCKS)
            assert errors == []
        finally:
            srv.stop()
            ctx.browser.close()
