"""Page-local script loading contracts for perf-audit reductions."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.support.asset_urls import entry_chain, strip_jinja_comments
from tests.support.source_scan_helpers import script_tag_containing
from tests.support.as_board_paths import name_in_page
from tests.support.as_board_paths import source as as_source


ROOT = Path(__file__).resolve().parents[2]
SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*\bsrc\s*=\s*(['\"])(.*?)\1[^>]*>", re.I | re.S)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _script_tag_containing(html: str, needle: str) -> str:
    return script_tag_containing(html, needle, SCRIPT_TAG_RE)


def _assert_deferred(html: str, needle: str) -> None:
    tag = _script_tag_containing(html, needle)
    assert re.search(r"\bdefer\b", tag), tag


def _assert_includes_chain(html: str, name: str) -> None:
    """엔트리가 읽을 목록 조각을 같은 템플릿이 함께 싣는지 본다(없으면 엔트리가 아무것도 못 싣는다)."""
    include = "{%% include 'partials/shared/js_chains/%s.html' %%}" % name
    assert include in strip_jinja_comments(html), f"목록 조각 include 가 없다: {name}"


@pytest.mark.parametrize(("entry", "template"), [
    ("erp-dashboard-entry", "templates/partials/shared/layout_scripts.html"),
    ("measurement-entry", "templates/measurement/partials/dashboard_scripts.html"),
    ("shipment-entry", "templates/shipment/partials/dashboard_scripts.html"),
])
def test_chain_files_are_not_loaded_again_beside_the_entry(entry: str, template: str) -> None:
    """엔트리가 싣는 파일을 같은 템플릿이 <script> 로 또 실으면, 한 화면에서 두 번 실행되고 탭을 바꿀 때마다 다시 돈다."""
    html = strip_jinja_comments(_read(template))
    twice = [path for path in entry_chain(entry) if path in html]
    assert not twice, f"{entry} 목록의 파일을 {template} 이 또 싣는다: {twice}"


def test_measurement_dashboard_uses_single_deferred_entry_not_inline_bundles() -> None:
    """실측 fragment 는 entry 1개(defer)만 로드하고, 7개 번들 <script src>는 fragment 밖(entry가 한꺼번에 받고 순서대로 실행).

    과거엔 7개가 fragment 안에 있어 erp-shell activateScripts()가 매 스왑 재파싱·재실행(5.8s).
    이제 measurement-entry.js 가 head.appendChild 로 load-once + foms:erp-shell-fragment-swapped 재init.
    """
    html = _read("templates/measurement/partials/dashboard_scripts.html")

    # entry 는 defer 로 1회 로드하고, 싣는 파일 목록 조각이 곁에 있다
    _assert_deferred(html, "js/measurement/measurement-entry.js")
    _assert_includes_chain(html, "measurement-entry")

    # 목록 조각의 순서 = 실행 순서(common_utils 첫번째, column-resizer 가 dashboard-columns 앞)
    chain = entry_chain("measurement-entry")
    order = [
        "js/runtime/common_utils.js",
        "js/measurement/dashboard.js",
        "js/measurement/mobile.js",
        "js/runtime/column-resizer.js",
        "js/measurement/dashboard-columns.js",
        "js/measurement/manual-rows.js",
        "js/measurement/image-export.js",
    ]
    assert chain[0] == order[0], f"measurement-entry 목록의 첫 파일이 {order[0]} 가 아니다: {chain[0]}"
    assert [name for name in chain if name in order] == order, f"measurement-entry 목록 누락 또는 순서 위반: {chain}"

    # html2canvas 는 여전히 사용 시점 lazy(전역 로드 금지)
    assert "html2canvas" not in html
    export_js = _read("static/js/measurement/image-export.js")
    assert "ensureHtml2canvas" in export_js


def test_order_detail_fragment_scripts_are_deferred_but_keep_include_order() -> None:
    layout = _read("templates/partials/shared/layout_scripts.html")
    construction = _read("templates/construction/partials/dashboard_body.html")

    # 주문 대시보드: 인라인 partial 은 퇴역 — layout 이 entry(defer) 1개만 싣고,
    # order-detail-fragment.js 는 entry 가 목록 조각을 읽어 동적 주입(렌더 비차단, G1).
    # fragment(헬퍼) → detail-dom(소비자) 로드 순서는 test_order_detail_two_phase_contract 가 커버.
    _assert_deferred(layout, "js/orders/erp-dashboard-entry.js")
    _assert_includes_chain(layout, "erp-dashboard-entry")
    assert "js/orders/order-detail-fragment.js" in entry_chain("erp-dashboard-entry")
    _assert_deferred(construction, "js/orders/order-detail-fragment.js")


def test_shipment_dashboard_uses_single_deferred_entry_not_inline_bundles() -> None:
    """출고 fragment 는 entry 1개(defer)만 로드하고, 번들 <script src>는 fragment 밖(entry가 한꺼번에 받고 순서대로 실행).

    과거엔 여러 개가 fragment 안에 있어 erp-shell activateScripts()가 매 스왑 재파싱·재실행(실측탭 5.8s 병).
    이제 shipment-entry.js 가 head.appendChild 로 load-once + foms:erp-shell-fragment-swapped 재init.
    """
    html = _read("templates/shipment/partials/dashboard_scripts.html")

    # entry 는 defer 로 1회 로드하고, 싣는 파일 목록 조각이 곁에 있다
    _assert_deferred(html, "js/shipment/shipment-entry.js")
    _assert_includes_chain(html, "shipment-entry")

    # 목록 조각의 순서 = 실행 순서(image-export 가 dashboard-columns 앞)
    chain = entry_chain("shipment-entry")
    order = [
        "js/shipment/image-export.js",
        "js/shipment/dashboard-columns.js",
    ]
    assert [name for name in chain if name in order] == order, f"shipment-entry 목록 누락 또는 순서 위반: {chain}"

    # html2canvas 는 여전히 사용 시점 lazy(전역 로드 금지)
    assert "html2canvas" not in html
    export_js = _read("static/js/shipment/image-export.js")
    assert "ensureHtml2canvas" in export_js


def test_drawing_handoff_script_is_deferred() -> None:
    html = _read("templates/drawing/partials/workbench_detail_body.html")

    _assert_deferred(html, "js/foms/drawing-handoff.js")


def test_drawing_customer_send_scripts_are_deferred_outside_v2_block() -> None:
    """도면 탭 고객 보내기 시트 JS(설계서 2026-09-29 §3.6 + Q5)는 defer 이고 v2 조건 블록 밖이다.

    블록 안에 두면 PC(v2 아님)에서 시트가 동작하지 않는다.
    """
    html = _read("templates/drawing/partials/workbench_detail_body.html")
    v2_block = html.index("{% if erp_mobile_v2_enabled %}\n<script")
    for needle in (
        "js/foms/drawing-customer-send.js",
        "js/foms/drawing-customer-send-self-sms.js",
        "js/foms/drawing-customer-ok.js",
        "js/foms/drawing-ok-scope.js",
        "js/foms/drawing-item-cancel.js",
        "js/foms/drawing-revision-edit.js",
        "js/foms/drawing-urgent-call-pc.js",
    ):
        _assert_deferred(html, needle)
        assert html.index(needle) < v2_block, needle


def test_mobile_order_detail_zoom_helper_is_deferred_before_mobile_bundles() -> None:
    html = _read("templates/orders/mobile_order_detail.html")

    _assert_deferred(html, "js/foms/attachment-preview-zoom.js")
    assert html.index("js/foms/attachment-preview-zoom.js") < html.index(
        "js/foms/mobile-detail-attachments.js"
    )


def test_schedule_map_module_loads_kakao_sdk_lazily_without_cdn_tag() -> None:
    """기준↔시공지 지도 = 공용 모듈의 카카오 SDK lazy 주입(모달 첫 오픈).

    AS 대시보드(가까운 일정 찾기)와 출고 대시보드(AS 일정 추천)가 같은 모듈을 쓴다.
    CDN 지도 script 태그 신규 금지(가드 G2) + defer 로만 모듈 로드(가드 G1).
    """
    module = _read("static/js/common/foms-schedule-map.js")

    # 로더는 사용 시점 주입 + window 싱글톤(프래그먼트 재실행 중복 주입 차단, 가드 G4)
    assert "dapi.kakao.com/v2/maps/sdk.js" in module
    assert "window.__fomsKakaoSdkPromise" in module
    assert "if (window.FOMS_SCHEDULE_MAP) return;" in module

    for page in (
        "templates/cs/partials/as_dashboard_body.html",
        "templates/shipment/partials/dashboard_main.html",
    ):
        html = as_source(page)
        assert "leaflet" not in html.lower(), page
        assert "dapi.kakao.com" not in html, page
        assert 'data-kakao-js-key="{{ kakao_js_key or \'\' }}"' in html, page
        _assert_deferred(html, "js/common/foms-schedule-map.js")

    dash = as_source("templates/cs/partials/as_dashboard_body.html")
    confirm = name_in_page("js/cs/as-push-confirm.js")
    _assert_deferred(dash, confirm)
    as_script = name_in_page("js/cs/as-dashboard.js")
    _assert_deferred(dash, as_script)
    # 새 화면은 두 일을 한 묶음에 담으므로 싣는 줄도 하나다.
    assert confirm == as_script or dash.index(confirm) < dash.index(as_script)

    # 지도 렌더 코드는 모듈 단독 소유 — 호출부에 카카오/Leaflet 잔재가 남으면 두 구현으로 재분기한다.
    for caller in ("static/js/cs/as-dashboard.js", "static/js/shipment/shipment-dashboard.js"):
        js = as_source(caller)
        assert "leaflet" not in js.lower(), caller
        assert "dapi.kakao.com" not in js, caller
        assert "FOMS_SCHEDULE_MAP.open(" in js, caller


def test_measurement_map_blocking_scripts_are_deferred() -> None:
    html = _read("templates/measurement/map_view.html")

    _assert_deferred(html, "bootstrap.bundle.min.js")
    _assert_deferred(html, "js/runtime/common_utils.js")


def test_erp_order_shared_scripts_are_deferred_with_preserved_globals() -> None:
    html = _read("templates/orders/partials/erp_order_js.html")
    shared_js = _read("static/js/orders/erp-order-shared.js")

    _assert_deferred(html, "js/foms/attachment-preview-zoom.js")
    _assert_deferred(html, "js/cs/as-push-confirm.js")
    _assert_deferred(html, "js/orders/erp-order-shared.js")
    assert html.index("js/foms/attachment-preview-zoom.js") < html.index(
        "js/cs/as-push-confirm.js"
    ) < html.index("js/orders/erp-order-shared.js")
    assert 'var ORDER_ID = parseInt(String(window.ORDER_ID || "0"), 10) || 0;' in shared_js
    assert 'typeof window.ERP_ORDER_ENABLED !== "undefined"' in shared_js
    assert "window.ERP_ORDER_ENABLED = ERP_ORDER_ENABLED;" in shared_js


def test_wdcalculator_bootstrap_chunks_are_deferred_before_dom_ready_host() -> None:
    html = _read("templates/wdcalculator/partials/wdcalculator_scripts_config.html")
    host = _read("templates/wdcalculator/partials/wdcalculator_scripts.html")
    entry = _read("static/js/wdcalculator/wdcalculator-entry.js")
    chunks = [
        "js/wdcalculator/shared.js",
        "js/wdcalculator/unsaved-exit-guard.js",
        "js/wdcalculator/layout-sync-wiring.js",
        "js/wdcalculator/composition.js",
        "js/wdcalculator/estimate-lifecycle.js",
        "js/wdcalculator/spec-width-eval.js",
        "js/wdcalculator/primary-form.js",
        "js/wdcalculator/pricing-core.js",
        "js/wdcalculator/category-picker.js",
        "js/wdcalculator/multi-add-picker.js",
    ]

    _assert_deferred(html, "js/wdcalculator/wdcalculator-entry.js")
    for needle in chunks:
        assert needle in html
        assert needle not in _script_tag_containing(html, "js/wdcalculator/wdcalculator-entry.js")
    positions = [html.index(needle) for needle in chunks]
    assert positions == sorted(positions), f"WDCalculator chunk order changed: {chunks}"
    assert html.count("<script src=") == 1
    assert "WdCalculatorEntry.ready" in host
    assert "DOMContentLoaded" in host
    assert "window.__WD_CALCULATOR_CHUNKS_READY = true;" in entry
    assert "script.async = false;" in entry
    assert "Promise.all(urls.map(loadScript))" in entry


def test_deferred_page_scripts_are_removed_from_global_sync_allowlist() -> None:
    guard = _read("tests/performance/test_perf_regression_guard.py")
    retired_keys = [
        "attachment-preview-zoom.js",
        "cdn:leaflet.js",
        "common_utils.js",
        "endpoint:channel_chat_pages.chat_scripts_js",
        "column-resizer.js",
        "composition.js",
        "dashboard-columns.js",
        "dashboard.js",
        "drawing-handoff.js",
        "erp-order-shared.js",
        "as-push-confirm.js",
        "estimate-lifecycle.js",
        "image-export.js",
        "layout-sync-wiring.js",
        "manual-rows.js",
        "mobile.js",
        "order-detail-fragment.js",
        "pricing-core.js",
        "primary-form.js",
        "shared.js",
        "spec-width-eval.js",
        "unsaved-exit-guard.js",
    ]

    for key in retired_keys:
        assert key not in guard
