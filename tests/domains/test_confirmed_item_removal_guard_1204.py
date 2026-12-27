"""도면 확정 뒤 주문 화면에서 제품 줄을 지우지 못하게 막기(2026-12-04, 주문 6121).

확정 뒤 제품 빼기는 '확정 뒤 제품 취소'만 쓴다. 서버는 폼 저장이 살아 있던 제품을 지우면 422 로
거부하고, 주문 화면은 × 를 누르면 같은 취소 창을 연다.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from foms.services.orders.confirmed_item_removal_guard import (
    ConfirmedItemRemovedError,
    guard_confirmed_item_removal,
)
from tests.support.drawing_detail_paths import ITEM_CANCEL_SCRIPT
from tests.domains.test_drawing_confirm_partial import (
    UID_A,
    UID_B,
    _confirmed_order,
    _login,
    _order,
    _sd,
    _user,
)

ROOT = Path(__file__).resolve().parents[2]


def _two(status="CONFIRMED"):
    return {"drawing_status": status, "items": [{"uid": UID_A, "product_name": "가"}, {"uid": UID_B, "product_name": "나"}]}


# ── 순수 판정 ─────────────────────────────────────────────────────────────

def test_removing_alive_item_after_confirm_is_rejected():
    old = _two()
    new = copy.deepcopy(old)
    new["items"] = new["items"][:1]
    with pytest.raises(ConfirmedItemRemovedError) as exc:
        guard_confirmed_item_removal(old, new)
    assert exc.value.status_code == 422 and exc.value.error_code == "ITEM_REMOVED_AFTER_CONFIRM"


def test_uidless_input_cannot_hide_removal_by_position():
    """uid 없이 들어온 입력은 위치로 uid 를 물려받는다 — 개수로도 잡아야 한다."""
    old = {"drawing_status": "CONFIRMED", "items": [{"product_name": "가"}, {"product_name": "나"}]}
    with pytest.raises(ConfirmedItemRemovedError):
        guard_confirmed_item_removal(old, {"items": [{"product_name": "나"}]})


@pytest.mark.parametrize("old, new", [
    # 확정 전에는 자유롭게 지운다.
    (_two("TRANSFERRED"), {"items": [{"uid": UID_A}]}),
    # 이미 취소된 제품 줄은 지워도 된다(살아 있는 제품은 그대로).
    ({"drawing_status": "CONFIRMED", "items": [{"uid": UID_A}, {"uid": UID_B, "cancel": {"reason": "other"}}]},
     {"items": [{"uid": UID_A}]}),
    # 제품을 더하거나 고치는 것은 막지 않는다.
    (_two(), {"items": [{"uid": UID_A, "product_name": "가2"}, {"uid": UID_B}, {"uid": "c" * 36}]}),
])
def test_allowed_changes_pass(old, new):
    guard_confirmed_item_removal(old, new)


# ── 폼 저장 API ───────────────────────────────────────────────────────────

def _put_items(client, oid, items):
    sd = _sd(oid)
    sd["items"] = items
    sd["parties"]["customer"]["phone"] = "010-1234-5678"
    sd["site"] = {"address_full": "부산 해운대로 1", "address_main": "부산 해운대로 1"}
    return client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd})


def test_form_save_removing_item_after_confirm_returns_422_and_keeps_items(client):
    _login(client, _user("rm_guard_a", role="ADMIN", team="CS"))
    oid, _, _ = _confirmed_order()
    before = [it["uid"] for it in _sd(oid)["items"]]
    res = _put_items(client, oid, [{"uid": UID_A, "product_name": "몰딩 여닫이장"}])
    body = res.get_json()
    assert res.status_code == 422, body
    assert body["success"] is False and body["code"] == "ITEM_REMOVED_AFTER_CONFIRM"
    assert "제품 취소" in body["message"]
    assert [it["uid"] for it in _sd(oid)["items"]] == before


def test_form_save_removing_item_before_confirm_still_works(client):
    _login(client, _user("rm_guard_b", role="ADMIN", team="CS"))
    oid, _, _ = _order()
    res = _put_items(client, oid, [{"uid": UID_A, "product_name": "몰딩 여닫이장"}])
    assert res.status_code == 200, res.get_json()
    assert [it["uid"] for it in _sd(oid)["items"]] == [UID_A]


# ── 주문 화면 ─────────────────────────────────────────────────────────────

def test_edit_page_renders_item_cancel_modal_for_confirmed_order(client):
    _login(client, _user("rm_guard_c", role="MANAGER", team="SALES"))
    oid, _, _ = _confirmed_order()
    html = client.get(f"/edit/{oid}").get_data(as_text=True)
    assert 'id="dwItemCancelModal"' in html and f'data-order-id="{oid}"' in html
    assert ITEM_CANCEL_SCRIPT in html


def test_edit_page_has_no_modal_before_confirm(client):
    _login(client, _user("rm_guard_d", role="MANAGER", team="SALES"))
    oid, _, _ = _order()
    html = client.get(f"/edit/{oid}").get_data(as_text=True)
    assert 'id="dwItemCancelModal"' not in html


def test_remove_button_asks_intercept_first():
    shared = (ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    cancel_js = (ROOT / "static/js/foms/drawing-item-cancel.js").read_text(encoding="utf-8")
    assert "window.fomsConfirmedItemRemoveIntercept?.(row, ev.currentTarget)" in shared
    assert "window.fomsConfirmedItemRemoveIntercept = function" in cancel_js
