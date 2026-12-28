"""주문 화면의 "본 시공자 · AS 기사 · 이력 한 줄"과 AS 접수 창 "AS 기사" 칸을 진짜 크롬으로 잰다(설계서 2026-12-22-as-main-installer-visible U4).

- AS 를 두 번 받은 주문: PC · 폰 화면에 본 시공자 줄, "AS 기사" 이름표, 이력 한 줄(`최초 고동일 › AS 이기복 › AS 김대수`)이 실제로 보인다.
- AS 를 안 받은 주문(음성 대조): 그 줄들이 없고 이름표는 지금 그대로 "시공 담당자".
- 접수 창: "AS 기사" 칸이 보이고, 고른 이름이 접수 요청 as_worker_names 에 실려 나간다. 안 고르면 그 키가 없다.

로컬 준비물 서버(파일 SQLite)를 띄운다. 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

HISTORY = "최초 고동일 › AS 이기복 › AS 김대수"
VISIBLE = "(sel) => [...document.querySelectorAll(sel)].filter(e => e.checkVisibility() && e.getBoundingClientRect().width > 0).map(e => e.innerText.replace(/\\s+/g, ' ').trim())"


def _ids(srv) -> tuple[int, int]:
    m = re.search(r"SEEDED as_owners as_order=(\d+) plain_order=(\d+)", Path(srv.log_path).read_text(encoding="utf-8"))
    return int(m.group(1)), int(m.group(2))


def _open(page, url: str) -> None:
    page.goto(url)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)


def _surface(page, viewport: str) -> str:
    """폰 폭이면 폰 꼴, 아니면 PC 꼴이 보이는 칸의 CSS 선택자 앞머리."""
    return ""  # 두 꼴이 한 문서에 있어도 보이는 칸만 잰다 (VISIBLE 이 걸러 낸다)


def test_order_screen_owners_and_receive_modal_in_real_chrome() -> None:
    pytest.importorskip("tools.qa.mockup_compare")
    from tools.qa import mockup_extract as mx
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    with sync_api.sync_playwright() as pw:
        try:
            mx.make_context(pw, "pc").browser.close()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("as_owners").start()
        opened = []
        try:
            as_id, plain_id = _ids(srv)
            for viewport in ("phone", "pc"):  # 접수는 마지막 PC 에서만 — 같은 주문을 두 번 접수하지 않는다
                ctx = mx.make_context(pw, viewport)
                opened.append(ctx)
                ctx.route(OUTSIDE, _outside)
                page = ctx.new_page()
                login(page, srv.base_url, *srv.login)
                root = _surface(page, viewport)

                _open(page, f"{srv.base_url}/edit/{as_id}")
                owners = page.evaluate(VISIBLE, f"{root} [data-erp-as-owners] .erp-as-owners__main")
                history = page.evaluate(VISIBLE, f"{root} [data-erp-as-history]")
                label = page.evaluate(VISIBLE, f"{root} label[for^='erp-construction-workers']")
                assert owners and "본 시공자" in owners[0] and "고동일" in owners[0], f"{viewport} 본 시공자 줄: {owners}"
                assert label == ["AS 기사"], f"{viewport} 시공자 칸 이름표: {label}"
                assert history and HISTORY in history[0] and "시공자 이력" in history[0], f"{viewport} 이력 한 줄: {history}"

                _open(page, f"{srv.base_url}/edit/{plain_id}")
                assert not page.evaluate(VISIBLE, f"{root} [data-erp-as-owners]"), f"{viewport}: AS 안 받은 주문에 나란히 칸이 보인다"
                assert not page.evaluate(VISIBLE, f"{root} [data-erp-as-history]"), f"{viewport}: AS 안 받은 주문에 이력 줄이 보인다"
                assert page.evaluate(VISIBLE, f"{root} label[for^='erp-construction-workers']") == ["시공 담당자"]

                # 접수 창 — AS 기사 칸이 보이고 고른 이름이 접수 요청에 실린다
                bodies: list[dict] = []
                page.on("request", lambda r: bodies.append(json.loads(r.post_data or "{}")) if r.url.endswith("/as/register") else None)
                page.locator("[data-erp-as-receive-open]:visible").first.click()
                page.wait_for_selector("#asReceiveModal.show")
                field = page.locator("#as-receive-worker-names")
                assert field.is_visible(), f"{viewport}: 접수 창에 AS 기사 칸이 안 보인다"
                assert field.input_value() == "", f"{viewport}: 창을 열 때는 비워 둔다"
                assert page.locator("label[for='as-receive-worker-names']").inner_text().strip() == "AS 기사"
                if viewport == "phone":
                    page.keyboard.press("Escape")
                    continue
                page.fill("#as-receive-content", "문짝이 처짐")
                field.fill("이기복")
                page.click("#as-receive-submit-btn")
                page.wait_for_timeout(2500)
                assert bodies, f"{viewport}: 접수 요청이 안 나갔다"
                assert bodies[0].get("as_worker_names") == ["이기복"], f"{viewport}: 요청 {bodies[0]}"
                # 새로 고치지 않아도 본 시공자 · 이름표 · 이력이 바뀐다(이름 칩이 이름표 for 를 '-entry' 로 바꿔도)
                assert page.evaluate(VISIBLE, "label[for^='erp-construction-workers']") == ["AS 기사"]
                owners = page.evaluate(VISIBLE, ".erp-as-owners__main")
                history = page.evaluate(VISIBLE, "[data-erp-as-history]")
                assert owners and "고동일" in owners[0], f"접수 직후 본 시공자 줄: {owners}"
                assert history and "최초 고동일 › AS 이기복" in history[0], f"접수 직후 이력: {history}"
                assert srv.egress_requests() == [], "바깥으로 나간 요청이 있다"
        finally:
            for ctx in opened:
                ctx.browser.close()
            srv.stop()
