"""사무실 AS 접수 앞 "시공 완료로 처리할까요?"(사장님 2026-12-24).

시공일이 지났는데 시공 단계에 머문 주문만 묻고, [네]면 시공 완료와 AS 접수가 함께 되어 [도면팀 부탁]이 바로 나온다.
[아니요] · 옛 호출은 지금처럼 AS 만 접수한다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

import pytest

from foms.services.datetime_kst import get_today_kst
from foms.services.orders.as_drawing_views import can_request
from foms.services.orders.state_axes import read_as_status, read_main_stage
from foms.services.shipment.main_installers import main_names
from tests.domains.test_as_cancel import _cancel, _login, _order, _reload

ROOT = Path(__file__).resolve().parents[2]


def _day(offset: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).isoformat()


def _dated(offsets=(-3,), *, stage="CONSTRUCTION", **extra) -> int:
    date = ", ".join(_day(o) for o in offsets)
    return _order(stage=stage, sd_extra={"schedule": {"construction": {"date": date}}, **extra})


def _ask(client, oid: int) -> bool:
    resp = client.get(f"/api/orders/{oid}/as/finish-ask")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()["data"]["ask"]


def _post(client, oid: int, **extra) -> dict:
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 문짝 처짐", **extra})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


@pytest.mark.parametrize(("offsets", "stage", "expected"), [
    ((-1,), "CONSTRUCTION", True),
    ((-5, -2), "CONSTRUCTION", True),
    ((0,), "CONSTRUCTION", False),        # 오늘 시공은 아직 하는 중일 수 있다
    ((-5, 2), "CONSTRUCTION", False),     # 남은 시공일이 있다
    ((), "CONSTRUCTION", False),          # 시공일이 안 적혔다
    ((-3,), "PRODUCTION", False),
    ((-3,), "CS", False),
    ((-3,), "COMPLETED", False),
])
def test_ask_only_when_every_construction_day_has_passed(client, offsets, stage, expected) -> None:
    _login(client)
    assert _ask(client, _dated(offsets, stage=stage)) is expected


def test_installer_is_not_asked(client) -> None:
    oid = _dated()
    _login(client, role="STAFF", team="CONSTRUCTION")
    assert _ask(client, oid) is False


def test_yes_finishes_construction_and_opens_as(client) -> None:
    _login(client, role="STAFF", team="CS")
    oid = _dated()
    body = _post(client, oid, finish_construction=True)
    assert body["main_flow_closed"] is True
    saved = _reload(oid)
    assert read_main_stage(saved) == "COMPLETED" and saved.erp_stage_code == "COMPLETED"
    assert read_as_status(saved) == "RECEIVED" and saved.status == "AS_RECEIVED"
    assert can_request(saved) is True
    # 완료 주문의 사무실 접수와 같다 — AS 기사 칸은 비고 본 시공자는 따로 남는다
    assert saved.structured_data["shipment"]["construction_workers"] == []
    assert main_names(saved.structured_data) == ["가짜기사"]
    # AS 접수를 취소해도 시공 완료는 남는다(시공이 끝난 것은 사실이다)
    assert _cancel(client, oid).status_code == 200
    back = _reload(oid)
    assert read_main_stage(back) == "COMPLETED" and back.status == "COMPLETED"
    assert back.structured_data["shipment"]["construction_workers"] == ["가짜기사"]


@pytest.mark.parametrize("extra", [{}, {"finish_construction": False}, {"finish_construction": "true"}])
def test_no_or_old_call_only_opens_as(client, extra) -> None:
    _login(client)
    oid = _dated()
    assert "main_flow_closed" not in _post(client, oid, **extra)
    saved = _reload(oid)
    assert read_main_stage(saved) == "CONSTRUCTION" and read_as_status(saved) == "RECEIVED"
    assert can_request(saved) is False
    assert saved.structured_data["shipment"]["construction_workers"] == ["가짜기사"]


@pytest.mark.parametrize("offsets", [(3,), ()])
def test_yes_on_order_that_would_not_be_asked_keeps_stage(client, offsets) -> None:
    _login(client)
    oid = _dated(offsets)
    assert _post(client, oid, finish_construction=True)["main_flow_closed"] is False
    assert read_main_stage(_reload(oid)) == "CONSTRUCTION"


def test_open_as_is_not_asked_again(client) -> None:
    _login(client)
    oid = _dated()
    _post(client, oid)
    assert _ask(client, oid) is False


def test_failed_register_leaves_construction_open(client) -> None:
    _login(client)
    oid = _dated()
    resp = client.post(f"/api/orders/{oid}/as/register", json={
        "as_content": "문짝", "shipping_scheduled_date": "12월 1일", "finish_construction": True})
    assert resp.status_code == 409
    assert read_main_stage(_reload(oid)) == "CONSTRUCTION"


# ── 진짜 크롬 ───────────────────────────────────────────────────────────────

def test_dialog_yes_no_cancel_in_real_chrome() -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    pytest.importorskip("tools.qa.mockup_compare")
    from tools.qa import mockup_extract as mx
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_compare import OUTSIDE, _outside, login

    with sync_api.sync_playwright() as pw:
        try:
            mx.make_context(pw, "pc").browser.close()
        except Exception as exc:  # 주 CI 는 브라우저가 없다
            pytest.skip(f"크롬 없음: {exc}")
        srv = FixtureServer("as_finish").start()
        opened = []
        try:
            log = Path(srv.log_path).read_text(encoding="utf-8")
            ids = {k: int(v) for k, v in re.findall(r"(past\d|future)=(\d+)", log)}
            # (화면, 주문, 누를 단추 — None 이면 창이 안 떠야 한다, 접수 뒤 단계)
            cases = [("pc", "past1", "네, 시공 끝났어요", "COMPLETED"), ("pc", "future", None, "CONSTRUCTION"),
                     ("phone", "past2", "아니요, 아직이에요", "CONSTRUCTION"),
                     ("phone", "past3", "네, 시공 끝났어요", "COMPLETED")]
            pages = {}
            for viewport in ("pc", "phone"):
                ctx = mx.make_context(pw, viewport)
                opened.append(ctx)
                ctx.route(OUTSIDE, _outside)
                pages[viewport] = ctx.new_page()
                login(pages[viewport], srv.base_url, *srv.login)
            for viewport, name, answer, stage in cases:
                page, oid = pages[viewport], ids[name]
                sent: list = []
                page.on("request", lambda r, s=sent: s.append(r.post_data_json) if r.url.endswith("/as/register") else None)
                page.goto(f"{srv.base_url}/edit/{oid}")
                page.wait_for_load_state("networkidle")
                page.locator("[data-erp-as-receive-open]:visible").first.click()
                page.wait_for_selector("#asReceiveModal.show")
                page.fill("#as-receive-content", "문짝이 처짐")
                page.click("#as-receive-submit-btn")
                dialog = page.locator("dialog.foms-as-finish")
                if answer is not None:
                    dialog.wait_for(state="visible")
                    text = dialog.inner_text()
                    assert "이 주문은 아직 시공 완료 처리가 안 됐습니다." in text and "시공 완료로 처리할까요?" in text
                    box = dialog.bounding_box()
                    assert box["x"] >= 0 and box["x"] + box["width"] <= page.viewport_size["width"]
                    if name == "past1":  # Esc = 접수도 멈춤, 접수 창과 쓰던 글은 그대로
                        page.keyboard.press("Escape")
                        dialog.wait_for(state="detached")
                        page.wait_for_timeout(500)
                        assert not sent and page.locator("#asReceiveModal.show").is_visible()
                        assert page.input_value("#as-receive-content") == "문짝이 처짐"
                        page.click("#as-receive-submit-btn")
                        dialog.wait_for(state="visible")
                    page.screenshot(path=str(Path(srv.log_path).parent / f"as_finish_{viewport}_{name}.png"))
                    dialog.get_by_role("button", name=answer).click()
                page.wait_for_selector("#asReceiveModal", state="hidden")
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(1000)
                assert len(sent) == 1, f"{name}: {sent}"
                assert sent[0].get("finish_construction") is (True if stage == "COMPLETED" else None), f"{name}: {sent}"
                assert page.evaluate("window.__erpLastStructuredData.workflow.stage") == stage, name
                saved = page.request.get(f"{srv.base_url}/api/orders/{oid}/structured").json()
                assert saved["structured_data"]["workflow"]["stage"] == stage, name
            pages["pc"].goto(f"{srv.base_url}/erp/as")
            pages["pc"].wait_for_load_state("networkidle")
            for name, shown in (("past1", 1), ("past3", 1), ("past2", 0), ("future", 0)):
                row = pages["pc"].locator(f"#as-row-{ids[name]}")
                assert row.count() == 1 and row.get_by_text("도면팀 부탁").count() == shown, name
            assert srv.egress_requests() == [], "바깥으로 나간 요청이 있다"
        finally:
            for ctx in opened:
                ctx.browser.close()
            srv.stop()
