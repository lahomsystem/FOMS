"""도면팀이 태블릿 펜으로 최종 도면을 저장하는 길을 진짜 크롬으로 끝까지 잰다(작업 카드 w-1219-8d79ff11 #41).

서버 API 시험(test_drawing_final_pen_*)은 PUT 을 직접 부르고, 펜 JS 시험은 확대 · 장 바꾸기만 돈다.
그래서 화면의 save()(foms-drawing-final-pen.js — FormData 에 payload.json · ink.png 를 넣어 PUT)가 보내는 주소나 값이
서버와 어긋나도 둘 다 초록이었다. 여기서는 도면팀 계정으로 태블릿(1280×800, 터치) 크롬에서
[펜으로 확인하고 저장] → 펜으로 선 긋기 → [최종 도면으로 저장]을 눌러 아래를 잰다.

- 화면이 보낸 PUT 이 이 주문의 /final-pen 으로 가서 200 · success 로 돌아온다.
- 펜 화면의 1번 장이 '최종 저장함'이 되고, 상세를 다시 열면 최종 도면 수가 0/3장 → 1/3장으로 오른다.
- DB 에 최종 도면 올림(final_upload) 전달 줄이 하나 생기고 지금 도면 1번이 펜으로 합친 그림으로 바뀐다.
- 파일로 올리는 [최종 도면 올리기] 단추는 펜 저장 앞뒤로 그대로 남아 있다.

로컬 준비물 서버(파일 SQLite · 로컬 저장소)를 띄운다. 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

HOST = "[data-dw-final-pen]"
COUNT = "() => (document.querySelector('[data-handover-card] [data-handover-count]') || {}).innerText || null"
UPLOAD_OK = """() => { const b = document.querySelector('[data-handover-card] [data-handover-upload]');
  return !!b && !b.disabled && b.checkVisibility() && b.innerText.trim() === '최종 도면 올리기'; }"""


def _order_id(srv) -> int:
    return int(re.search(r"SEEDED drawing_final_pen order=(\d+)", Path(srv.log_path).read_text(encoding="utf-8")).group(1))


def _order_sd(srv, order_id: int) -> dict:
    """준비물 서버의 파일 SQLite 에서 주문 structured_data 를 바로 읽는다(서버 판단을 거치지 않게)."""
    con = sqlite3.connect(str(Path(srv.egress_log).parent / "qa.db"))
    try:
        raw = con.execute("SELECT structured_data FROM orders WHERE id = ?", (order_id,)).fetchone()[0]
    finally:
        con.close()
    return json.loads(raw) if isinstance(raw, str) else raw


def _pen(cdp, kind: str, x: float, y: float, down: bool) -> None:
    """진짜 펜 사건(CDP pointerType pen) — 태블릿 펜이 막히면 마우스로 긋는 시험은 모른다(판정 #57 반례)."""
    cdp.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 1 if down else 0,
                                          "clickCount": 1, "pointerType": "pen", "force": 0.6 if down else 0})


def _pen_tap(page, cdp, selector: str) -> None:
    b = page.locator(selector).bounding_box()
    x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    _pen(cdp, "mousePressed", x, y, True)
    _pen(cdp, "mouseReleased", x, y, False)


def _draw(page, cdp) -> None:
    """도면 그림 위에 진짜 펜 사건으로 선 하나를 긋는다(손가락은 움직이기 몫)."""
    box = page.locator(f"{HOST} .pp-vimg").first.bounding_box()
    assert box and box["width"] > 200, f"펜 화면에 도면 그림이 떠야 한다: {box}"
    x0, y0 = box["x"] + box["width"] * 0.3, box["y"] + box["height"] * 0.35
    _pen(cdp, "mouseMoved", x0, y0, False)
    _pen(cdp, "mousePressed", x0, y0, True)
    for i in range(1, 20):
        _pen(cdp, "mouseMoved", x0 + i * 12, y0 + i * 6, True)
        page.wait_for_timeout(10)
    _pen(cdp, "mouseReleased", x0 + 19 * 12, y0 + 19 * 6, False)
    page.wait_for_timeout(300)


def test_drawing_team_saves_final_drawing_with_pen_on_tablet() -> None:
    pytest.importorskip("tools.qa.mockup_compare")  # 화면 시험 도구가 없는 가지(운영 승격 가지)에서는 건너뛴다
    from tools.qa import mockup_extract as mx
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    with sync_api.sync_playwright() as pw:
        try:
            ctx = mx.make_context(pw, "tablet")
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("drawing_final_pen").start()
        try:
            oid = _order_id(srv)
            detail = f"{srv.base_url}/erp/drawing-workbench/{oid}"
            before = _order_sd(srv, oid)
            first_key = before["drawing_current_files"][0]["key"]
            page = ctx.new_page()
            ctx.route(OUTSIDE, _outside)
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_viewport_size({"width": 1280, "height": 800})
            login(page, srv.base_url, *srv.login_for("drafter"))
            page.goto(detail)
            page.wait_for_load_state("networkidle")
            assert page.evaluate("matchMedia('(pointer: coarse)').matches"), "태블릿(터치) 조건에서 재야 한다"
            assert page.evaluate(COUNT) == "0/3장"
            assert page.evaluate(UPLOAD_OK), "파일로 올리는 [최종 도면 올리기]가 있어야 한다"

            cdp = ctx.new_cdp_session(page)
            _pen_tap(page, cdp, "[data-handover-card] [data-handover-pen]")  # 펜으로 누른다(12-21 "펜으로 안 눌러지네")
            page.wait_for_function("(h) => { const e = document.querySelector(h); return e && !e.hidden; }", arg=HOST)
            page.wait_for_function("(h) => { const i = document.querySelector(h + ' [data-pp-v-img]');"
                                   " return i && i.complete && i.naturalWidth > 0; }", arg=HOST)
            page.wait_for_timeout(500)
            save = page.locator(f'{HOST} [data-pp-pen="save"]')
            _draw(page, cdp)
            assert save.is_enabled()

            with page.expect_response(lambda r: r.request.method == "PUT" and "/final-pen" in r.url) as got:
                _pen_tap(page, cdp, f'{HOST} [data-pp-pen="save"]')
            resp = got.value
            assert resp.url == f"{srv.base_url}/api/orders/{oid}/final-pen", resp.url
            assert resp.status == 200, resp.text()[:300]
            body = resp.json()
            assert body["success"] is True, body
            assert body["data"]["handover"]["uploaded"] == 1 and body["data"]["handover"]["total"] == 3, body
            assert resp.request.headers.get("content-type", "").startswith("multipart/form-data")
            raw = resp.request.post_data_buffer or b""
            payload = json.loads(re.search(rb'filename="payload.json"\r\nContent-Type: application/json\r\n\r\n(.+?)\r\n--',
                                           raw, re.S).group(1))
            assert payload["key"] == first_key and payload["seen_key"] == first_key, payload
            assert payload["objects"], "그은 선이 기록 원본에 실려 가야 한다"
            assert b'filename="ink.png"' in raw and b"\x89PNG" in raw, "펜 기록 그림(ink.png)도 같이 가야 한다"

            page.wait_for_function("(h) => { const b = document.querySelector(h + ' [data-dw-fp-sheet=\"0\"]');"
                                   " return !!b && /최종 저장함/.test(b.getAttribute('aria-label') || ''); }", arg=HOST)
            # 화면의 최종 도면 수 — 다시 열면 0/3 → 1/3
            page.goto(detail)
            page.wait_for_load_state("networkidle")
            assert page.evaluate(COUNT) == "1/3장"
            hint = page.evaluate("() => (document.querySelector('[data-handover-hint]') || {}).innerText || ''")
            assert "3장 중 1장" in hint, hint
            assert page.evaluate(UPLOAD_OK), "펜으로 저장한 뒤에도 [최종 도면 올리기]가 남아 있어야 한다"

            # DB — 최종 도면 올림 줄 하나 · 지금 도면 1번이 펜으로 합친 그림
            after = _order_sd(srv, oid)
            finals = [h for h in after["drawing_transfer_history"] if h.get("final_upload")]
            assert len(finals) == 1, finals
            new_key = after["drawing_current_files"][0]["key"]
            assert new_key != first_key and new_key == body["data"]["current_key"], (first_key, new_key)
            assert [f["key"] for f in finals[0]["files"]] == [new_key]
            assert (Path(srv.egress_log).parent / "uploads" / new_key).stat().st_size > 0, "합친 그림 파일이 저장소에 있어야 한다"
            assert [f["key"] for f in after["drawing_current_files"][1:]] == \
                [f["key"] for f in before["drawing_current_files"][1:]], "나머지 장은 그대로"
            assert errors == []
            assert srv.egress_requests() == []
        finally:
            srv.stop()
            ctx.browser.close()
