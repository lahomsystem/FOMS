"""품목 "도면 없음" 표시 — 주문 입력 · 저장 · 도면 확정 뒤 잠금(설계서 2026-12-16-blank-drawing-sheets (B)).

영업이 주문 입력에서 품목마다 "도면 없음"을 체크한다. 저장하면 ``items[].no_drawing = True`` 로 남고,
도면이 확정된 뒤에는 폼이 바꿔 보내도 서버가 옛 값을 지킨다. 바뀐 것은 변경 기록에 "도면 없음"으로 남는다.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.audit_message_display import path_label
from foms.services.orders.item_no_drawing import is_no_drawing, keep_item_no_drawing
from foms.services.orders.structured_diff import ITEM_FIELDS, diff_structured
from models import OrderFieldChange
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


def _doc(status, a=False, b=False):
    items = [{"uid": UID_A, "product_name": "몰딩 여닫이장"}, {"uid": UID_B, "product_name": "운임추가"}]
    if a:
        items[0]["no_drawing"] = True
    if b:
        items[1]["no_drawing"] = True
    return {"drawing_status": status, "items": items}


def _marks(sd):
    return [bool(it.get("no_drawing")) for it in sd["items"]]


# ── 순수 판정 ─────────────────────────────────────────────────────────────

def test_before_confirm_the_form_value_wins_and_false_drops_the_key():
    old = _doc("TRANSFERRED", a=True)
    new = copy.deepcopy(old)
    new["items"][0]["no_drawing"] = False
    new["items"][1]["no_drawing"] = True
    assert keep_item_no_drawing(old, new) == 0
    assert "no_drawing" not in new["items"][0] and new["items"][1]["no_drawing"] is True


def test_after_confirm_the_old_value_is_kept_whatever_the_form_sends():
    old = _doc("CONFIRMED", b=True)
    new = copy.deepcopy(old)
    new["items"][0]["no_drawing"] = True
    new["items"][1]["no_drawing"] = False
    assert keep_item_no_drawing(old, new) == 2
    assert _marks(new) == [False, True]


def test_after_confirm_matching_is_by_uid_not_position():
    """확정 뒤 품목 순서가 바뀌어도 표시는 제 품목을 따라간다."""
    old = _doc("CONFIRMED", b=True)
    new = copy.deepcopy(old)
    new["items"].reverse()
    keep_item_no_drawing(old, new)
    assert [(it["uid"], bool(it.get("no_drawing"))) for it in new["items"]] == [(UID_B, True), (UID_A, False)]


def test_after_confirm_a_new_item_cannot_be_marked():
    old = _doc("CONFIRMED")
    new = copy.deepcopy(old)
    new["items"].append({"uid": "c" * 36, "product_name": "철거비", "no_drawing": True})
    keep_item_no_drawing(old, new)
    assert "no_drawing" not in new["items"][2]


def test_confirm_reads_nested_drawing_status_too():
    """확정 판정은 effective_drawing_status 와 같다 — 최상위가 없으면 drawing.status 를 본다."""
    old = {"drawing": {"status": "confirmed"}, "items": [{"uid": UID_A, "no_drawing": True}]}
    new = {"items": [{"uid": UID_A, "no_drawing": False}]}
    keep_item_no_drawing(old, new)
    assert new["items"][0]["no_drawing"] is True


def test_a_save_that_does_not_know_the_key_keeps_the_old_value():
    """태블릿 실측 폼처럼 이 칸을 모르는 입력 길이 키를 빼고 보내도 표시가 사라지지 않는다."""
    old = _doc("TRANSFERRED", a=True)
    new = {"items": [{"uid": UID_A, "product_name": "몰딩 여닫이장"}, {"uid": UID_B}]}
    keep_item_no_drawing(old, new)
    assert _marks(new) == [True, False]


@pytest.mark.parametrize("value, expected", [
    (True, True), ("true", True), ("on", True), (False, False), ("false", False), ("", False), (None, False), (1, False),
])
def test_only_true_like_values_count(value, expected):
    assert is_no_drawing({"no_drawing": value}) is expected


def test_change_is_audited_with_its_label():
    assert "no_drawing" in ITEM_FIELDS
    old = _doc("TRANSFERRED")
    new = _doc("TRANSFERRED", b=True)
    paths = {c["path"] for c in diff_structured(old, new, max_changes=-1).changes}
    assert "items.1.no_drawing" in paths
    assert path_label("items.1.no_drawing") == "2번 품목 도면 없음"


# ── 폼 저장 API ───────────────────────────────────────────────────────────

def _put(client, oid, marks):
    sd = _sd(oid)
    for item, mark in zip(sd["items"], marks):
        item["no_drawing"] = mark
    sd["parties"]["customer"]["phone"] = "010-1234-5678"
    sd["site"] = {"address_full": "부산 해운대로 1", "address_main": "부산 해운대로 1"}
    return client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd})


def test_save_then_read_keeps_the_mark_and_records_it(client):
    _login(client, _user("nodraw_a", role="ADMIN", team="CS"))
    oid, _, _ = _order()
    res = _put(client, oid, [False, True])
    assert res.status_code == 200, res.get_json()
    assert _marks(_sd(oid)) == [False, True]
    read = client.get(f"/api/orders/{oid}/structured").get_json()
    assert [bool(it.get("no_drawing")) for it in read["structured_data"]["items"]] == [False, True]
    db_session.expire_all()
    rows = db_session.query(OrderFieldChange).filter(OrderFieldChange.order_id == oid).all()
    assert any(r.path_template == "items.*.no_drawing" and r.item_uid == UID_B for r in rows)


def test_before_confirm_the_mark_can_be_cleared(client):
    _login(client, _user("nodraw_b", role="ADMIN", team="CS"))
    oid, _, _ = _order()
    assert _put(client, oid, [True, True]).status_code == 200
    assert _put(client, oid, [False, True]).status_code == 200
    assert _marks(_sd(oid)) == [False, True]


def test_after_confirm_the_server_keeps_the_old_mark(client):
    _login(client, _user("nodraw_c", role="ADMIN", team="CS"))
    oid, _, _ = _order()
    assert _put(client, oid, [False, True]).status_code == 200
    _confirm(oid)
    res = _put(client, oid, [True, False])
    assert res.status_code == 200, res.get_json()
    assert _marks(_sd(oid)) == [False, True]


def test_after_confirm_inline_patch_cannot_change_the_mark(client, monkeypatch):
    monkeypatch.setenv("FOMS_INLINE_EDIT_ENABLED", "true")
    _login(client, _user("nodraw_d", role="ADMIN", team="CS"))
    oid, _, _ = _confirmed_order()
    res = client.patch(f"/api/orders/{oid}/structured/fields", json={"field": "items.0.no_drawing", "value": "true"})
    assert res.status_code == 200, res.get_json()
    assert _marks(_sd(oid)) == [False, False]


def _confirm(oid):
    from models import Order

    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_status"] = "CONFIRMED"
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


# ── 주문 입력 화면(JS) ────────────────────────────────────────────────────

def test_order_form_has_the_checkbox_collects_it_and_locks_after_confirm():
    js = (ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    assert 'data-erp="no_drawing"' in js and "도면 없음" in js
    assert "inp.type === 'checkbox' ? !!inp.checked : inp.value" in js
    assert "item.no_drawing === true ? ' checked' : ''" in js
    assert "erpApplyNoDrawingLock(itemsWrap, sd)" in js
    assert "erpApplyNoDrawingLock(row, window.__erpLastStructuredData)" in js
    assert 'style="' not in js.split("const noDrawingBox")[1].split("itemFieldsHtml")[0]
