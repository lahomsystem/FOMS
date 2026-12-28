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
    from tests.support.ship_setup_paths import (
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
    from tests.support import ship_setup_paths
    from tests.domains.test_auth_finance import _login, _make_user
    from tests.domains.test_orderer_freelancer_option import _options, _order

    client = app.test_client()
    _login(client, _make_user("ADMIN", None))
    page_html = client.get("/erp/shipment-settings").get_data(as_text=True)
    own_script = ship_setup_paths.SAVE_SCRIPT      # 새 화면은 카드 스크립트가 파일로 따로 있다
    if own_script and not (ROOT / "static" / own_script).is_file():
        pytest.skip("화면 묶음을 아직 만들지 않았다(npm run build)")
    page_html = re.sub(r"<script[^>]*src=[^>]*></script>",      # 바깥 스크립트 없이 카드 스크립트만
                       lambda tag: tag[0] if own_script and own_script in tag[0] else "", page_html)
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
            if own_script and path.endswith(own_script):
                return route.fulfill(path=ROOT / "static" / own_script, content_type="text/javascript; charset=utf-8")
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


def test_removing_a_freelancer_name_from_the_list_removes_it_from_the_order_screen(app) -> None:
    """프리랜서로 켜 둔 최진호도 목록에서 빼면 발주사 칸에서 빠진다(2026-12-21 사장님 답 '목록에 있는 것만 보이기')."""
    from tests.domains.test_auth_finance import _login, _make_user
    from tests.domains.test_orderer_freelancer_option import _freelancer, _options, _order

    _freelancer("최진호")
    client = app.test_client()
    _login(client, _make_user("ADMIN", None))
    order_id = _order()
    assert _options(client.get(f"/edit/{order_id}").get_data(as_text=True), "erp-orderer-select")[0] == DEFAULTS
    version = client.get("/api/erp/shipment-settings").get_json()["version"]
    saved = client.post("/api/erp/shipment-settings",
                        json={"orderer_options": ["라홈", "하우드", "숨고", "AHWI"], "settings_version": version})
    assert saved.status_code == 200, saved.get_data(as_text=True)
    html = client.get(f"/edit/{order_id}").get_data(as_text=True)
    assert all(values == ["라홈", "하우드", "숨고", "AHWI"] for values in _options(html, "erp-orderer-select"))


def test_wizard_default_and_blank_draft_follow_first_name(app) -> None:
    """라홈을 빼거나 뒤로 옮기면 새 주문 첫 발주사(숨은 값)와 '빈 초안' 판정도 목록 첫 이름을 따른다."""
    import re

    from flask import g, render_template

    from foms.services.order_draft_blank import is_blank_draft_data
    from tests.domains.test_auth_finance import _login, _make_user

    client = app.test_client()
    _login(client, _make_user("ADMIN", None))
    version = client.get("/api/erp/shipment-settings").get_json()["version"]
    assert client.post("/api/erp/shipment-settings",
                       json={"orderer_options": ["하우드", "AHWI"], "settings_version": version}).status_code == 200
    with app.test_request_context("/"):
        g.current_user = None
        html = render_template("orders/wizard/step1_basic.html", today="2030-01-01")
        assert re.search(r'id="wiz-orderer" name="orderer" data-wizard-field value="하우드"', html)
        assert is_blank_draft_data({"orderer": "하우드"}, today_kst="2030-01-01") is True
        assert is_blank_draft_data({"orderer": "라홈"}, today_kst="2030-01-01") is False


def test_tablet_measure_form_draws_saved_names_in_real_browser(app) -> None:
    """출고 설정에서 저장한 이름을 태블릿 실측 입력의 발주사 칸이 진짜 크롬에서 그대로 그린다."""
    import re

    from flask import g, render_template_string

    sync_api = pytest.importorskip("playwright.sync_api")
    from tests.domains._upload_screen_harness import _UP, _run_screen
    from tests.domains.test_auth_finance import _login, _make_user

    client = app.test_client()
    _login(client, _make_user("ADMIN", None))
    names = ["하우드", "AHWI", '가짜"발주사&']  # 기본값과 달라야 기본값으로 넘어간 것과 갈린다
    version = client.get("/api/erp/shipment-settings").get_json()["version"]
    assert client.post("/api/erp/shipment-settings",
                       json={"orderer_options": names, "settings_version": version}).status_code == 200
    # 실제 템플릿의 여는 태그를 앱의 Jinja 로 그린다(속성 이름이나 이스케이프가 바뀌면 여기서 잡힌다).
    source = (ROOT / "templates/measurement/partials/tablet_split_body.html").read_text(encoding="utf-8")
    tag = re.search(r'<section class="foms-tablet-measure-detail".*?}}">', source).group(0)
    with app.test_request_context("/"):
        g.current_user = None
        opening = render_template_string(tag)
    body = opening + '<div data-foms-tablet-measure-status></div><div data-foms-tablet-measure-detail></div></section>'
    drawn: list[list[str]] = []

    def drive(page):
        page.evaluate("window.FomsTabletMeasureForm.load(5, {})")
        page.wait_for_selector('[data-tmf-field="orderer_select"]', state="attached", timeout=10000)
        drawn.append(page.eval_on_selector_all('[data-tmf-field="orderer_select"] option', "els => els.map(e => e.value)"))

    api = [("GET", r"/api/orders/5/structured$", {"success": True, "structured_data": {
        "items": [{"name": "장"}], "parties": {"orderer": {"name": "AHWI"}}}, "mutation_version": 1})]
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # 브라우저가 깔리지 않은 곳(주 CI)
            pytest.skip(f"크롬 없음: {exc}")
        _run_screen(browser, body, [_UP, ("foms/tablet-measure-form.js", False)], drive, api=api, expect=0, wait_s=1)
        browser.close()
    assert drawn == [names]
