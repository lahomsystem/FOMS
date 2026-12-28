"""전달 창 "어느 제품 도면인가요?"를 진짜 크롬으로 끝까지 누른다(시안 docs/design/mockups/drawing-item-link-mockup.html).

제품마다 시공일이 다른 주문에서: 안 고르면 빨간 줄이 서고 요청이 안 나간다 · 바꾸는 도면의 제품을 이어받는다 · 고른 제품이 저장된다 ·
교체 대상 그림은 잘리지 않는다. 로컬 준비물 서버(파일 SQLite)를 띄운다. 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from tests.support.drawing_detail_paths import ITEM_LINK_SOURCE

sync_api = pytest.importorskip("playwright.sync_api")

ITEMS = [{"uid": f"00000000-0000-4000-8000-{n:012d}", "product_name": name, "spec_width": "1200", "quantity": 1,
          "construction_date": day}
         for n, name, day in ((1, "붙박이장", "2026-12-28"), (2, "신발장", "2026-12-28"), (3, "거실장", "2026-12-30"))]
U1, U2, U3 = (item["uid"] for item in ITEMS)


def _sd(db: str, oid: int) -> dict:
    with closing(sqlite3.connect(db, timeout=10)) as con:
        return json.loads(con.execute("SELECT structured_data FROM orders WHERE id = ?", (oid,)).fetchone()[0])


def _seed(db: str, oid: int) -> None:
    sd = _sd(db, oid)
    sd["items"] = ITEMS
    sd["drawing_current_files"][0]["item_uids"] = [U1]  # 첫 도면만 제품이 정해져 있다
    with closing(sqlite3.connect(db, timeout=10)) as con:
        con.execute("UPDATE orders SET structured_data = ? WHERE id = ?", (json.dumps(sd), oid))
        con.commit()


def _replace_first_drawing(page, png: Path) -> None:
    sent: list[str] = []
    page.on("request", lambda r: sent.append(r.url) if "/transfer-drawing" in r.url else None)
    page.locator('[data-bs-target="#dwTransferModal"]:visible').first.click()
    page.wait_for_selector("#dwTransferModal.show")
    page.select_option("#dw-transfer-mode", "REPLACE")
    page.locator("#dw-transfer-target-cards .drawing-target-card").first.click()
    picture = page.locator("#dw-transfer-target-cards .drawing-target-preview img").first
    assert picture.evaluate("el => [getComputedStyle(el).objectFit, el.parentElement.clientHeight]") == ["contain", 170]
    page.set_input_files("#dw-transfer-files", str(png))
    sync_api.expect(page.locator("#dw-transfer-preview .dip-ok")).to_contain_text("붙박이장 · 시공 12/28(월)")

    page.click("#btn-submit-transfer")
    rows = page.locator("[data-dip-current] .dip-row.is-missing")  # 남는 두 장은 제품이 안 정해졌다
    sync_api.expect(rows).to_have_count(2)
    assert sent == [], "제품을 다 고르기 전에는 보내지 않는다"
    now = page.locator("[data-dip-current] .dip-row")
    now.nth(0).locator("button", has_text="신발장").click()
    now.nth(1).locator("button", has_text="거실장").click()
    now.nth(1).locator("button", has_text="신발장").click()  # 한 장에 제품 둘
    page.fill("#dw-transfer-note", "문짝 고침")
    page.click("#btn-submit-transfer")
    page.wait_for_url("**/*tab=timeline*")


def test_item_button_keeps_the_mockup_padding() -> None:
    """workbench-fix.css 를 나중에 불러도 제품 단추 여백은 시안(6px 14px) 그대로다. 서버 없이 스타일만 잰다."""
    root = Path(__file__).resolve().parents[2]
    styles = "".join(f"<style>{(root / name).read_text(encoding='utf-8')}</style>"
                     for name in (ITEM_LINK_SOURCE, "static/css/contexts/drawing/workbench-fix.css"))  # 화면이 부르는 순서
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        page = browser.new_page()
        page.set_content(f'{styles}<button class="dfx-chip dip-chip">안방 붙박이장<small>시공 12/28(월)</small></button>')
        padding = page.locator(".dip-chip").evaluate("el => getComputedStyle(el).padding")
        browser.close()
    assert padding == "6px 14px"


def test_item_pick_reaches_the_order_from_the_screen(tmp_path) -> None:
    pytest.importorskip("tools.qa.mockup_compare")  # 화면 시험 도구가 없는 가지(운영 승격 가지)에서는 건너뛴다
    from PIL import Image

    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    png = tmp_path / "fixed.png"
    Image.new("RGB", (600, 400), "white").save(png)
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("drawing_final_pen").start()
        try:
            log = Path(srv.log_path).read_text(encoding="utf-8")
            oid = int(re.search(r"SEEDED drawing_final_pen order=(\d+)", log).group(1))
            db = str(Path(srv.egress_log).parent / "qa.db")
            _seed(db, oid)
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, service_workers="block")
            ctx.route(OUTSIDE, _outside)
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: d.accept())
            login(page, srv.base_url, *srv.login_for("drafter"))
            page.goto(f"{srv.base_url}/erp/drawing-workbench/{oid}")
            page.wait_for_load_state("networkidle")
            _replace_first_drawing(page, png)
            files = _sd(db, oid)["drawing_current_files"]
            uids = sorted(tuple(sorted(f.get("item_uids") or [])) for f in files)
            assert uids == [(U1,), (U2,), (U2, U3)], files
            assert next(f for f in files if f["filename"] == png.name)["item_uids"] == [U1]
            assert errors == []
        finally:
            srv.stop()
            browser.close()
