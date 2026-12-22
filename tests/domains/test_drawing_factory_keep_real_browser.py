"""전달 창의 '기존 유지'와 바로 반영 때 공장 고르기를 진짜 크롬으로 끝까지 누른다(작업 카드 w-1222-c8bf3ede #6).

서버 시험(test_final_upload_keep_current · test_drawing_hotfix_factory)은 요청을 직접 보내므로, 화면에서 선택지가 사라지거나
고른 공장이 요청에 실리지 않아도 통과했다. 여기서는 도면팀 계정으로 화면을 눌러 보낸 뒤 DB 에 남은 값을 잰다.

- 고객컨펌 주문: [최종 도면 올리기] → '기존 유지' → 파일 없이 0/3장이 3/3장이 되고 지금 도면은 그대로다.
- 시공 단계 주문: 작업실 전달 창에서 전달 대기 도면 둘의 공장을 서로 바꾸고 새 파일 두 장은 1공장 · 2공장으로 갈라 보내면 고른 대로
  저장되고 단계는 그대로다.
- 시공 단계 주문: 마법사 저장 창에서 2공장으로 보낸 뒤 화면을 새로 열지 않고 또 보내도 2공장이 유지된다.
  [일괄 저장]으로 여러 시트의 공장을 한꺼번에 바꿔도 시트마다 고른 대로 저장된다.
- 시공 단계 주문: 2공장 도면을 파일로 바꾸면서 공장을 안 누르면 2공장을 이어받고, 안 누른 대기 도면은 요청에 안 실린다.
  도면을 바꾸면서 공장을 직접 누르면(도면을 고르기 전이든 뒤든) 누른 대로 저장된다.

로컬 준비물 서버(파일 SQLite · 로컬 저장소)를 띄운다. 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

COUNT = "() => (document.querySelector('[data-handover-card] [data-handover-count]') || {}).innerText || null"


def _db(srv) -> str:
    return str(Path(srv.egress_log).parent / "qa.db")


def _order_sd(srv, oid: int) -> dict:
    con = sqlite3.connect(_db(srv))
    try:
        return json.loads(con.execute("SELECT structured_data FROM orders WHERE id = ?", (oid,)).fetchone()[0])
    finally:
        con.close()


def _pending(srv, oid: int, sd: dict, sheets: tuple[str, ...]) -> dict:
    """전달 대기함 — 지금 도면 그림을 새 판 이름으로 베껴 둔다."""
    uploads, out = Path(srv.egress_log).parent / "uploads", {}
    for f in sd["drawing_current_files"]:
        sid = f.get("sheet_id")
        if sid in sheets:
            key = f"orders/{oid}/drawing_wizard/exports/{sid}-v2.png"
            (uploads / key).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(uploads / f["key"], uploads / key)
            out[sid] = {"key": key, "filename": f"{sid}-v2.png", "at": "2026-12-22 10:00", "sheet_name": sid}
    assert set(out) == set(sheets), out
    return out


def _to_construction(srv, oid: int, *, pending: tuple[str, ...] = (), second: tuple[str, ...] = ()) -> None:
    """같은 주문을 시공 단계로 옮기고 마법사 시트 셋을 심는다. ``pending`` = 전달 대기 시트, ``second`` = 처음에 2공장인 시트."""
    sd = _order_sd(srv, oid)
    sd["workflow"]["stage"] = "CONSTRUCTION"
    sd["drawing_factory"] = {"sheets": {sid: 2 for sid in second}, "files": {}}
    line = {"id": "o1", "type": "line", "pts": [0, 0, 300, 200]}
    sd["drawing_wizard"] = {"v": 1, "pending": _pending(srv, oid, sd, pending), "sheets": [
        {"id": f"s{j}", "name": f"시트{j}", "form": {}, "objects": [line]} for j in range(3)]}
    con = sqlite3.connect(_db(srv), timeout=10)
    try:
        con.execute("UPDATE orders SET structured_data = ?, status = 'CONSTRUCTION', erp_stage_code = 'CONSTRUCTION'"
                    " WHERE id = ?", (json.dumps(sd), oid))
        con.commit()
    finally:
        con.close()


def _send(page, button: str) -> dict:
    """보내기 단추를 누르고, 되묻는 창이 뜨면 [그래도 보내기]까지 눌러 성공한 요청의 몸을 돌려준다."""
    done: list = []

    def seen(resp) -> None:
        if "/transfer-drawing" in resp.url and resp.request.method == "POST":
            done.append(resp)

    page.on("response", seen)
    try:
        page.click(button)
        again = page.locator("button:visible", has_text="그래도 보내기")
        for _ in range(60):
            if done and done[-1].ok:
                break
            if again.count():
                again.last.click()
            page.wait_for_timeout(250)
    finally:
        page.remove_listener("response", seen)
    assert done, "보내기 요청이 나가야 한다"
    assert done[-1].ok, done[-1].text()[:300]
    body = json.loads(done[-1].request.post_data)
    if button == "#btn-submit-transfer":  # 작업실은 보낸 뒤 스스로 이력 탭으로 옮겨 간다 — 안 기다리면 다음 이동과 부딪힌다
        page.wait_for_url("**/*tab=timeline*")
    return body


def _keep_current(page, srv, oid: int, detail: str) -> None:
    before = _order_sd(srv, oid)
    page.goto(detail)
    page.wait_for_load_state("networkidle")
    assert page.evaluate(COUNT) == "0/3장"
    page.click("[data-handover-card] [data-handover-upload]")
    page.wait_for_selector("#dwTransferModal.show")
    option = page.locator('#dw-transfer-mode option[value="KEEP"]')
    assert option.inner_text().strip() == "기존 유지"
    page.select_option("#dw-transfer-mode", "KEEP")
    assert not page.locator("#dw-transfer-dropzone").is_visible(), "'기존 유지'는 파일을 받지 않는다"
    body = _send(page, "#btn-submit-transfer")
    assert body["keep_current"] is True and body["files"] == [], body

    after = _order_sd(srv, oid)
    assert after["drawing_current_files"] == before["drawing_current_files"]
    assert after["drawing_transfer_history"][-1]["final_upload"] is True
    page.goto(detail)
    page.wait_for_load_state("networkidle")
    assert page.evaluate(COUNT) == "3/3장"


def _workbench_factory(page, srv, oid: int, detail: str, pngs: list[Path]) -> None:
    _to_construction(srv, oid, pending=("s0", "s1"), second=("s0",))
    page.goto(detail)
    page.wait_for_load_state("networkidle")
    page.locator('[data-bs-target="#dwTransferModal"]:visible').first.click()
    page.wait_for_selector("#dwTransferModal.show")
    for sid, was, pick in (("s0", "2", "1"), ("s1", "1", "2")):  # 두 방향 모두 바꾼다
        group = page.locator(f'#dwTransferModal [data-hfp][data-sheet-id="{sid}"]')
        assert group.locator(f'[data-fac="{was}"]').get_attribute("aria-pressed") == "true"
        group.locator(f'[data-fac="{pick}"]').click()
    page.set_input_files("#dw-transfer-files", [str(p) for p in pngs])
    page.locator('[data-hfp-file-rows] [data-file-index="1"] [data-fac="2"]').click()  # 첫 파일은 1공장 그대로
    new_sheet = page.locator("[data-dfx-pick-rows] button, [data-dfx-pick-rows] label", has_text="새 도면")
    assert new_sheet.count() == 2
    for i in range(2):
        new_sheet.nth(i).click()
    page.fill("#dw-transfer-note", "2공장으로 옮김")
    body = _send(page, "#btn-submit-transfer")

    after = _order_sd(srv, oid)
    current = after["drawing_current_files"]
    assert len(current) == 5 and [f["key"].rsplit("/", 1)[-1] for f in current[:2]] == ["s0-v2.png", "s1-v2.png"], current
    new_key = next(f["key"] for f in current if f.get("filename") == pngs[1].name)
    assert after["drawing_factory"]["sheets"] == {"s1": 2}, (body, after["drawing_factory"])
    assert after["drawing_factory"]["files"] == {new_key: 2}, (body, after["drawing_factory"])
    assert after["workflow"]["stage"] == "CONSTRUCTION"


def _wizard_factory(page, srv, oid: int, detail: str) -> None:
    _to_construction(srv, oid)
    page.goto(f"{detail}/wizard")
    page.wait_for_load_state("networkidle")
    for pick in ("2", None):  # 두 번째는 아무것도 안 고르고 이어서 또 보낸다
        page.click("#dws-btn-save")
        send = page.locator('[data-savesend="send"]')
        send.wait_for()
        if not send.is_checked():
            send.check()
        page.locator("#dws-savesend .hfp-row").first.wait_for()
        if pick:
            page.locator(f'#dws-savesend [data-fac="{pick}"]').first.click()
        assert page.locator('#dws-savesend [data-fac="2"]').first.get_attribute("aria-pressed") == "true"
        page.fill("[data-savesend-note]", "공장 확인")
        _send(page, "[data-savesend-go]")
        page.locator("#dws-savesend").wait_for(state="hidden")
        after = _order_sd(srv, oid)
        assert after["drawing_factory"]["sheets"] == {"s0": 2}, after["drawing_factory"]
        assert after["workflow"]["stage"] == "CONSTRUCTION"


def _wizard_second_sheet(page, srv, oid: int, detail: str) -> None:
    """둘째 시트를 열고 [저장] — 고르는 줄은 첫 시트가 아니라 열어 둔 시트의 것이다."""
    _to_construction(srv, oid)
    page.goto(f"{detail}/wizard")
    page.wait_for_load_state("networkidle")
    page.locator("#dws-tabbar .dws-tab").nth(1).click(position={"x": 12, "y": 12})  # 가운데는 복사 단추다
    page.click("#dws-btn-save")
    send = page.locator('[data-savesend="send"]')
    send.wait_for()
    if not send.is_checked():
        send.check()
    row = page.locator("#dws-savesend .hfp-row")
    row.first.wait_for()
    assert row.count() == 1 and row.locator(".hfp-name").inner_text() == "시트1"
    row.locator('[data-fac="2"]').click()
    page.fill("[data-savesend-note]", "공장 확인")
    _send(page, "[data-savesend-go]")
    after = _order_sd(srv, oid)
    assert after["drawing_factory"]["sheets"] == {"s1": 2}, after["drawing_factory"]


def _wizard_all_factory(page, srv, oid: int, detail: str) -> None:
    _to_construction(srv, oid, second=("s0",))
    page.goto(f"{detail}/wizard")
    page.wait_for_load_state("networkidle")
    page.click("#dws-btn-save-all")
    send = page.locator('[data-savesend="send"]')
    send.wait_for()
    if not send.is_checked():
        send.check()
    rows = page.locator("#dws-savesend .hfp-row")
    rows.nth(2).wait_for()
    for i, pick in enumerate(("1", "2", "2")):  # s0 은 2 → 1, s1 · s2 는 1 → 2
        rows.nth(i).locator(f'[data-fac="{pick}"]').click()
    page.fill("[data-savesend-note]", "공장 확인")
    _send(page, "[data-savesend-go]")
    after = _order_sd(srv, oid)
    assert after["drawing_factory"]["sheets"] == {"s1": 2, "s2": 2}, after["drawing_factory"]
    assert after["workflow"]["stage"] == "CONSTRUCTION"


def _workbench_untouched_factory(page, srv, oid: int, detail: str, png: Path) -> None:
    """공장을 안 누른 줄 — 2공장 도면을 파일로 바꾸면 2공장을 이어받고, 그사이 남이 바꾼 공장도 덮지 않는다."""
    _to_construction(srv, oid, pending=("s1", "s2"), second=("s0",))
    page.goto(detail)
    page.wait_for_load_state("networkidle")
    sd = _order_sd(srv, oid)
    old_key = next(f["key"] for f in sd["drawing_current_files"] if f.get("sheet_id") == "s0")
    nth = [f["key"] for f in sd["drawing_current_files"]].index(old_key) + 1
    sd["drawing_factory"]["sheets"]["s1"] = 2  # 화면을 연 뒤 다른 사람이 s1 을 2공장으로 바꿨다
    con = sqlite3.connect(_db(srv), timeout=10)
    try:
        con.execute("UPDATE orders SET structured_data = ? WHERE id = ?", (json.dumps(sd), oid))
        con.commit()
    finally:
        con.close()
    page.locator('[data-bs-target="#dwTransferModal"]:visible').first.click()
    page.wait_for_selector("#dwTransferModal.show")
    page.set_input_files("#dw-transfer-files", [str(png)])
    page.locator("[data-dfx-pick-rows] button", has_text=re.compile(rf"도면 {nth}(?!\d)")).first.click()
    shown = page.locator('[data-hfp-file-rows] [data-file-index="0"] [data-fac="2"]')
    sync_api.expect(shown).to_have_attribute("aria-pressed", "true", timeout=3000)  # 바꿀 도면의 공장이 보인다
    page.locator('#dwTransferModal [data-hfp][data-sheet-id="s2"] [data-fac="2"]').click()
    page.locator('#dwTransferModal .dw-pending-checkbox[value="s2"]').uncheck()  # 공장을 골랐어도 안 보내는 도면은 빠진다
    page.fill("#dw-transfer-note", "상판 고침")
    body = _send(page, "#btn-submit-transfer")
    assert "sheet_factories" not in body, body

    after = _order_sd(srv, oid)
    entry = next(f for f in after["drawing_current_files"] if f.get("filename") == png.name)
    table = after["drawing_factory"]
    assert old_key not in [f["key"] for f in after["drawing_current_files"]]
    assert table["files"].get(entry["key"]) == 2 or table["sheets"].get(entry.get("sheet_id")) == 2, (entry, table)
    assert table["sheets"].get("s1") == 2 and "s2" not in table["sheets"], table


def _workbench_replace_and_pick(page, srv, oid: int, detail: str, pngs: list[Path]) -> None:
    """있던 도면을 파일로 바꾸면서 공장도 누른다 — 도면을 고르기 전에 눌러도, 고른 뒤에 눌러도 누른 대로 저장된다."""
    _to_construction(srv, oid, second=("s1",))
    page.goto(detail)
    page.wait_for_load_state("networkidle")
    sids = [f.get("sheet_id") for f in _order_sd(srv, oid)["drawing_current_files"]]
    page.locator('[data-bs-target="#dwTransferModal"]:visible').first.click()
    page.wait_for_selector("#dwTransferModal.show")
    page.set_input_files("#dw-transfer-files", [str(p) for p in pngs])

    def pick(i: int, sid: str) -> None:
        name = re.compile(rf"도면 {sids.index(sid) + 1}(?!\d)")
        page.locator("[data-dfx-pick-rows] .dfx-pick-row").nth(i).locator("button", has_text=name).click()

    def factory(i: int, fac: int):
        return page.locator(f'[data-hfp-file-rows] [data-file-index="{i}"] [data-fac="{fac}"]')

    factory(0, 1).click()  # 1공장을 먼저 누르고 2공장 도면을 고른다
    pick(0, "s1")
    pick(1, "s2")          # 1공장 도면을 고른 뒤 2공장을 누른다
    factory(1, 2).click()
    page.fill("#dw-transfer-note", "상판 고침")
    body = _send(page, "#btn-submit-transfer")

    after = _order_sd(srv, oid)
    table, saved = after["drawing_factory"], []
    for png in pngs:
        entry = next(f for f in after["drawing_current_files"] if f.get("filename") == png.name)
        saved.append(2 if table["files"].get(entry["key"]) == 2 or table["sheets"].get(entry.get("sheet_id")) == 2 else 1)
    assert saved == [1, 2], (body, table)


def test_keep_current_and_factory_pick_reach_the_order_from_the_screen(tmp_path) -> None:
    pytest.importorskip("tools.qa.mockup_compare")  # 화면 시험 도구가 없는 가지(운영 승격 가지)에서는 건너뛴다
    from PIL import Image

    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    pngs = [tmp_path / "new-a.png", tmp_path / "new-b.png"]
    more = [tmp_path / "fix-b.png", tmp_path / "fix-c.png"]
    for p, color in zip([*pngs, tmp_path / "fix-a.png", *more], ("white", "ivory", "beige", "linen", "snow")):
        Image.new("RGB", (600, 400), color).save(p)
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("drawing_final_pen").start()
        try:
            log = Path(srv.log_path).read_text(encoding="utf-8")
            oid = int(re.search(r"SEEDED drawing_final_pen order=(\d+)", log).group(1))
            detail = f"{srv.base_url}/erp/drawing-workbench/{oid}"
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, service_workers="block")
            ctx.route(OUTSIDE, _outside)
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: d.accept())
            login(page, srv.base_url, *srv.login_for("drafter"))

            _keep_current(page, srv, oid, detail)
            _workbench_factory(page, srv, oid, detail, pngs)
            _wizard_factory(page, srv, oid, detail)
            _wizard_second_sheet(page, srv, oid, detail)
            _wizard_all_factory(page, srv, oid, detail)
            _workbench_untouched_factory(page, srv, oid, detail, tmp_path / "fix-a.png")
            _workbench_replace_and_pick(page, srv, oid, detail, more)
            assert errors == []
            assert srv.egress_requests() == []
        finally:
            srv.stop()
            browser.close()
