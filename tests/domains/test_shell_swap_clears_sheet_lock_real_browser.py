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

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

LOCKS = "() => [document.documentElement.className, document.body.className].join(' ')"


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


def _tap_tab(page, label: str) -> None:
    page.evaluate(
        "(t) => [...document.querySelectorAll('.erp-mobile-bottom-nav a')].find(a => a.innerText.trim() === t).click()",
        label,
    )
    page.wait_for_timeout(1200)


def test_tab_swap_with_sheet_open_keeps_page_scrollable() -> None:
    pytest.importorskip("tools.qa.mockup_compare")  # 화면 시험 도구가 없는 가지(운영 승격 가지)에서는 건너뛴다 — fixtures 폴더만 넘어가도 속지 않게 실제로 쓰는 모듈로 잰다
    from tools.qa import mockup_extract as mx
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    with sync_api.sync_playwright() as pw:
        try:
            ctx = mx.make_context(pw, "phone")
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("installer_dayoff").start()
        try:
            page = ctx.new_page()
            ctx.route(OUTSIDE, _outside)
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            login(page, srv.base_url, *srv.login_for("installer"))
            page.set_viewport_size({"width": 390, "height": 500})  # 카드 한 장으로도 화면이 넘치게
            page.goto(srv.base_url + "/erp/construction/dashboard?date=2026-12-24")
            page.wait_for_load_state("networkidle")
            cdp = ctx.new_cdp_session(page)
            assert _swipe_up(cdp, page) > 100, "대조군: 창을 열기 전에는 손가락으로 밀면 내려가야 한다"

            # 완료 준비 창을 연 채로 출고 탭 → 다시 시공 탭(가운데만 갈아 끼움)
            page.evaluate("window.openCompleteGate(document.querySelector('.fld-card[data-order-id]').dataset.orderId)")
            page.wait_for_timeout(500)
            assert "foms-cgate-open" in page.evaluate(LOCKS)
            _tap_tab(page, "출고")
            _tap_tab(page, "시공")
            assert "/erp/construction/dashboard" in page.url
            assert "foms-cgate-open" not in page.evaluate(LOCKS)
            assert _swipe_up(cdp, page) > 20, "창이 사라졌으면 화면도 다시 밀려야 한다"

            # 재시공 접수 창(body.fld-rm-lock)을 연 채로 폰 '뒤로'
            page.evaluate("document.body.classList.add('fld-rm-lock')")  # 창 여는 코드와 같은 표시
            page.go_back()
            page.wait_for_timeout(1200)
            assert "fld-rm-lock" not in page.evaluate(LOCKS)
            assert errors == []
        finally:
            srv.stop()
            ctx.browser.close()
