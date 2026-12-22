"""주문 화면의 "본 시공자 · AS 기사 · 시공자 이력" 한 줄과 AS 접수 창 "AS 기사" 칸 — 설계서 2026-12-22-as-main-installer-visible U4.

사장님 말씀: "메인 시공자는 as 접수를 해도 빠지면 안 돼" · "as 접수 시에는 별도 지정 할 수 있어야 되며" · "최초 고동일 > AS 이기복 > AS 김대수".
접수 · 완료는 실제 API 를 거쳐 만든다(주입한 가짜 줄 금지). 접수 창이 as_worker_names 를 실어 보내는지는
진짜 크롬 시험(test_order_screen_as_owners_real_browser.py)이 잰다.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from flask import render_template

from tests.domains.test_as_cancel import _login, _order, _register, _reload

ROOT = Path(__file__).resolve().parents[2]
HISTORY = "최초 가짜기사 › AS 가짜이기복 › AS 가짜김대수"


def _complete(client, oid: int) -> None:
    resp = client.post("/api/update_order_field",
                       json={"order_id": oid, "field": "as_completed_date", "value": "2026-11-05"})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _as_order_with_two_cycles(client) -> int:
    oid = _order(stage="COMPLETED")
    _register(client, oid, "첫 접수", as_worker_names=["가짜이기복"])
    _complete(client, oid)
    _register(client, oid, "둘째 접수", as_worker_names=["가짜김대수"])
    return oid


def _render(app, tpl: str, oid: int) -> str:
    with app.test_request_context("/"):
        return render_template(tpl, order=_reload(oid), erp_order_enabled=True)


def test_edit_page_shows_main_installer_as_technician_and_history_line(client) -> None:
    _login(client)
    oid = _as_order_with_two_cycles(client)
    html = client.get(f"/edit/{oid}").get_data(as_text=True)
    assert "본 시공자" in html and "가짜기사" in html
    assert 'for="erp-construction-workers">AS 기사</label>' in html
    assert "시공자 이력" in html and HISTORY in html


@pytest.mark.parametrize("tpl", ["orders/partials/erp_order_tab.html", "orders/partials/erp_order_tab_mobile.html"], ids=["pc", "mobile"])
def test_both_surfaces_show_owners_row_and_history(client, tpl: str) -> None:
    _login(client)
    oid = _as_order_with_two_cycles(client)
    from app import app
    html = _render(app, tpl, oid)
    assert "data-erp-as-owners" in html
    assert 'data-erp-as-main-names>가짜기사</span>' in html
    assert 'for="erp-construction-workers">AS 기사</label>' in html
    assert HISTORY in html


@pytest.mark.parametrize("tpl", ["orders/partials/erp_order_tab.html", "orders/partials/erp_order_tab_mobile.html"], ids=["pc", "mobile"])
def test_order_without_as_looks_the_same_as_before(client, tpl: str) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    from app import app
    html = _render(app, tpl, oid)
    assert "data-erp-as-owners" not in html and "data-erp-as-history" not in html
    assert "본 시공자" not in html and "시공자 이력" not in html
    assert 'for="erp-construction-workers">시공 담당자</label>' in html


def test_as_without_picked_technician_shows_main_and_placeholder_but_no_history(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "안 고른 접수")
    from app import app
    html = _render(app, "orders/partials/erp_order_tab.html", oid)
    assert 'data-erp-as-main-names>가짜기사</span>' in html
    assert 'placeholder="미정 — 이름 입력 후 Enter"' in html
    assert "data-erp-as-history" not in html


@pytest.mark.parametrize("tpl", ["orders/partials/erp_order_tab.html", "orders/partials/erp_order_tab_mobile.html"], ids=["pc", "mobile"])
def test_receive_modal_has_as_technician_field(client, tpl: str) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    from app import app
    html = _render(app, tpl, oid)
    assert 'id="as-receive-worker-names"' in html and 'list="as-receive-worker-options"' in html
    assert 'for="as-receive-worker-names">AS 기사</label>' in html
    assert "안 고르면 미정으로 둡니다." in html


def test_shared_js_sends_as_worker_names_only_on_new_reception() -> None:
    js = (ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    assert "regPayload.as_worker_names = asWorkerNames" in js
    assert "window.__erpAsReceiveMode === 'edit' || erpAsReceiveWorkersKept())\n                    ? [] : erpAsReceiveWorkerNames()" in js
    assert "erpToggleAsReceiveBlock('as-receive-worker-wrap', mode !== 'edit'" in js


def test_technician_phone_receive_sheet_does_not_get_the_field() -> None:
    """사장님 답 "사무실 접수 창만" — 기사 폰 시공 탭 접수 창은 손대지 않는다."""
    assert "as_worker_names" not in (ROOT / "static/js/construction/dashboard.js").read_text(encoding="utf-8")
