"""발주사 선택지를 출고 설정에서 넣고 빼기(2026-12-21 사장님: 있던 것 + AHWI 를 기본으로).

출고 설정 '기본 설정' 탭 '발주사' 목록 → 주문 화면 · 새 주문 접수 · 태블릿 실측의 발주사 칸 선택지.
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = ["라홈", "하우드", "숨고", "AHWI", "최진호"]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_schema_accepts_orderer_options_and_keeps_them_when_absent() -> None:
    from foms.services.shipment_reference import (
        ShipmentReferenceDuplicateError,
        project_to_legacy_shape,
        validate_reference_payload,
    )

    canonical = validate_reference_payload({"orderer_options": [" 라홈 ", "", "가짜발주사"]})
    assert canonical["orderer_options"] == ["라홈", "가짜발주사"]
    assert "orderer_options" not in validate_reference_payload({})
    with pytest.raises(ShipmentReferenceDuplicateError):
        validate_reference_payload({"orderer_options": ["라홈", "라홈"]})
    assert project_to_legacy_shape({"orderer_options": ["가짜발주사"]})["orderer_options"] == ["가짜발주사"]


def test_loaded_options_fall_back_to_defaults_when_never_saved_or_emptied() -> None:
    from foms.services.erp_shipment_settings import _project_loaded_settings

    assert _project_loaded_settings({})["orderer_options"] == DEFAULTS
    assert _project_loaded_settings({"orderer_options": []})["orderer_options"] == DEFAULTS
    assert _project_loaded_settings({"orderer_options": ["하우드", "가짜발주사"]})["orderer_options"] == [
        "하우드", "가짜발주사"]


def test_screens_read_the_setting_instead_of_fixed_names() -> None:
    for rel in ("templates/orders/partials/erp_order_tab.html", "templates/orders/partials/erp_order_tab_mobile.html",
                "templates/orders/wizard/step1_basic.html"):
        html = _read(rel)
        assert "foms_orderer_select_options()" in html
        assert '<option value="숨고">' not in html
    assert "data-orderer-options=" in _read("templates/measurement/partials/tablet_split_body.html")
    js = _read("static/js/foms/tablet-measure-form.js")
    assert "ORDERER_SELECT_OPTIONS" not in js and 'ordererName === "숨고"' not in js
    body = _read("templates/shipment/partials/settings_body.html")
    assert 'id="list-orderer_options"' in body and "out.orderer_options" in body


def test_saved_list_reaches_the_order_screen(app) -> None:
    """출고 설정 저장 API 로 넣고 뺀 목록이 주문 화면 발주사 칸에 그대로 나온다."""
    from tests.domains.test_auth_finance import _login, _make_user
    from tests.domains.test_orderer_freelancer_option import _options, _order

    client = app.test_client()
    _login(client, _make_user("ADMIN", None))
    version = client.get("/api/erp/shipment-settings").get_json()["version"]
    saved = client.post("/api/erp/shipment-settings",
                        json={"orderer_options": ["하우드", "AHWI", "가짜발주사"], "settings_version": version})
    assert saved.status_code == 200, saved.get_data(as_text=True)

    html = client.get(f"/edit/{_order()}").get_data(as_text=True)
    assert _options(html, "erp-orderer-select")[0] == ["하우드", "AHWI", "가짜발주사"]
    settings_html = client.get("/erp/shipment-settings").get_data(as_text=True)
    assert 'value="가짜발주사"' in settings_html


def test_settings_card_add_remove_save_in_real_browser(app) -> None:
    """진짜 크롬에서 출고 설정 '발주사' 카드의 추가 · × · 저장 단추를 누르면 그 목록이 저장되고 주문 화면에 나온다."""
    import json
    import re

    sync_api = pytest.importorskip("playwright.sync_api")
    from tests.domains.test_auth_finance import _login, _make_user
    from tests.domains.test_orderer_freelancer_option import _options, _order

    client = app.test_client()
    _login(client, _make_user("ADMIN", None))
    page_html = client.get("/erp/shipment-settings").get_data(as_text=True)
    page_html = re.sub(r"<script[^>]*src=[^>]*></script>", "", page_html)      # 바깥 스크립트 없이 카드 스크립트만
    posted: list[dict] = []

    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # 브라우저가 깔리지 않은 곳(주 CI)
            pytest.skip(f"크롬 없음: {exc}")
        page = browser.new_context(service_workers="block").new_page()

        def _serve(route):
            req = route.request
            path = req.url.split("?")[0]
            if path.endswith("/api/erp/shipment-settings") and req.method == "POST":
                body = json.loads(req.post_data or "{}")
                posted.append(body)
                resp = client.post("/api/erp/shipment-settings", json=body,
                                   headers={"If-Match": req.headers.get("if-match", "")})
                return route.fulfill(status=resp.status_code, body=resp.get_data(as_text=True),
                                     content_type="application/json")
            if path.endswith("/erp/shipment-settings"):
                return route.fulfill(body=page_html, content_type="text/html; charset=utf-8")
            return route.fulfill(status=404, body="")

        page.route("**/*", _serve)
        page.goto("http://foms.test/erp/shipment-settings")
        card = "#list-orderer_options"
        assert page.eval_on_selector_all(f"{card} input", "els => els.map(e => e.value)") == DEFAULTS
        page.locator(f"{card} li", has=page.locator('input[value="숨고"]')).locator(".btn-remove-setting").click()
        page.click('.btn-add-setting[data-key="orderer_options"]')
        page.locator(f"{card} input").last.fill("가짜발주사")
        page.click("#btn-save-settings")
        page.wait_for_function("document.getElementById('save-status').textContent === '저장되었습니다.'")
        browser.close()

    assert posted[0]["orderer_options"] == ["라홈", "하우드", "AHWI", "최진호", "가짜발주사"]
    html = client.get(f"/edit/{_order()}").get_data(as_text=True)
    assert _options(html, "erp-orderer-select")[0] == ["라홈", "하우드", "AHWI", "최진호", "가짜발주사"]
