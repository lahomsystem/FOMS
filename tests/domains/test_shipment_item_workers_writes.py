"""제품별 시공자 — 주문 단위로 들어오는 쓰기(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §5.4 · §5.5 · §11 writes).

가장 큰 위험(§15): 주문서 · 실측 태블릿 저장이 연 순간의 합친 목록을 늘 다시 보낸다 — 서버 보호가 빠지면 저장 한 번에 품목
칸이 무너진다. 여기서 본다: 주문서 저장(옛 사본 · 바꾼 시공자 칸 · 품목 더하기 = 빈 칸 §2.3-7), AS 탭 칸 저장(안전 규칙),
AS 접수(비우기) · 접수 취소(되돌리기), 확정 뒤 품목 취소(정규화). 이름은 지어낸 것.
"""
from __future__ import annotations

import datetime
import itertools

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.separate_install import judge_order
from models import Order, SystemSetting, User
from tests.domains.test_as_cancel import _cancel, _register
from tests.support import order_save_paths

_seq = itertools.count(1)
U1, U2, U3 = (f"00000000-0000-4000-8000-0000000002{n}0" for n in (1, 2, 3))
SPLIT = {U1: ["가짜박성호"], U2: ["가짜최동욱"]}
SETTINGS = {
    "construction_workers": [{"name": "가짜박성호", "capacity": 30, "off_dates": []},
                             {"name": "가짜최동욱", "capacity": 30, "off_dates": []}],
    "separate_installers": [{"name": "가짜행거외주", "kind": "outsource"}],
}


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _item(width: str, uid: str | None = None, **extra) -> dict:
    it = {"product_name": f"가짜장{width}", "spec_width": width, "quantity": 1, **extra}
    if uid:
        it["uid"] = uid
    return it


def _order(*, stage: str = "CONSTRUCTION", split: dict | None = SPLIT, **sd_extra) -> int:
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    shipment: dict = {"construction_workers": ["가짜박성호", "가짜최동욱"]}
    if split is not None:
        shipment["item_workers"] = dict(split)
    sd = {"workflow": {"stage": stage}, "parties": {"customer": {"name": "가짜고객", "phone": "010-0000-0000"}},
          "site": {"address_full": "가짜시 가짜로 1"},
          "items": [_item("2400", U1), _item("2100", U2)], "schedule": {"construction": {"date": _d(1)}},
          "shipment": shipment, **sd_extra}
    order = Order(received_date=_d(), customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status=stage, manager_name="가짜영업", is_erp_order=True, erp_stage_code=stage,
                  structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _login(client, *, role: str = "ADMIN", team: str = "CS") -> User:
    n = next(_seq)
    user = User(username=f"itemwrites_{n}", password=generate_password_hash("x"), role=role, team=team,
                name=f"가짜직원{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _sd(oid: int) -> dict:
    db_session.expire_all()
    return db_session.get(Order, oid).structured_data


def _quiet_form_side_effects(monkeypatch) -> None:
    monkeypatch.setattr(*order_save_paths.patch_target("record_structured_events"), lambda *a, **k: None)
    monkeypatch.setattr(*order_save_paths.patch_target("apply_structured_side_effects"), lambda *a, **k: None)
    monkeypatch.setattr(*order_save_paths.patch_target("finalize_draft_state"), lambda *a, **k: False)


def _form_put(client, oid: int, *, shipment: dict, items: list | None = None):
    """주문서 폼처럼 — 연 순간의 shipment 사본을 통째로 되실어 보낸다."""
    sd = dict(_sd(oid))
    sd["shipment"] = shipment
    if items is not None:
        sd["items"] = items
    return client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd, "structured_schema_version": 1})


# --------------------------------------------------------------------------- #
# 주문서 · 실측 태블릿 저장(§5.4 첫 줄 · §2.3-10 서버 쪽)
# --------------------------------------------------------------------------- #
NEWER = {U1: ["가짜박성호"], U2: ["가짜행거외주"]}


def _open_form_then_change_items_elsewhere(client, monkeypatch) -> tuple[int, dict]:
    """폼을 연 뒤(그때 사본 = SPLIT) 출고표에서 둘째 품목을 외주로 바꾼 주문 — (주문 번호, 폼이 들고 있는 옛 사본)."""
    oid = _order()
    _quiet_form_side_effects(monkeypatch)
    _login(client)
    stale = dict(_sd(oid)["shipment"])
    res = client.post(f"/api/erp/shipment/update/{oid}", json={"item_workers": {U2: ["가짜행거외주"]}})
    assert res.status_code == 200, res.get_data(as_text=True)
    return oid, stale


def test_form_save_cannot_overwrite_items_or_change_the_locked_worker_field(client, monkeypatch) -> None:
    oid, stale = _open_form_then_change_items_elsewhere(client, monkeypatch)
    assert _form_put(client, oid, shipment=stale).status_code == 200
    shipment = _sd(oid)["shipment"]
    assert shipment["item_workers"] == NEWER and shipment["construction_workers"] == ["가짜박성호", "가짜행거외주"]
    # 나눈 주문의 폼 시공자 칸은 버린다(§2.3-10 — 화면 잠금은 다음 단계, 서버가 먼저 지킨다)
    changed = {"construction_workers": ["가짜새사람"], "item_workers": {U1: ["가짜새사람"]}}
    assert _form_put(client, oid, shipment=changed).status_code == 200
    shipment = _sd(oid)["shipment"]
    assert shipment["item_workers"] == NEWER and shipment["construction_workers"] == ["가짜박성호", "가짜행거외주"]


def test_form_save_would_revert_items_without_protection(client, monkeypatch) -> None:
    """대조군: 서버 소유 칸 · 나눈 주문 보호를 빼면 같은 폼 저장이 옛 사본으로 품목 칸을 되돌린다 — 보호가 실제로 막고 있다."""
    oid, stale = _open_form_then_change_items_elsewhere(client, monkeypatch)
    owned = tuple(k for k in order_save_paths.shipment_server_owned_keys if k != "item_workers")
    monkeypatch.setattr(*order_save_paths.patch_target("shipment_server_owned_keys"), owned)
    monkeypatch.setattr(*order_save_paths.patch_target("is_split"), lambda sd: False)
    assert _form_put(client, oid, shipment=stale).status_code == 200
    assert _sd(oid)["shipment"]["item_workers"] == SPLIT


def test_plain_order_form_save_still_writes_the_worker_field(client, monkeypatch) -> None:
    """나누지 않은 주문은 지금처럼 폼 시공자 칸을 받는다(음성 대조군)."""
    oid = _order(split=None)
    _quiet_form_side_effects(monkeypatch)
    _login(client)
    assert _form_put(client, oid, shipment={"construction_workers": ["가짜새사람"]}).status_code == 200
    assert _sd(oid)["shipment"] == {"construction_workers": ["가짜새사람"]}


def test_item_added_on_form_after_split_is_empty_and_counts_unassigned(client, monkeypatch) -> None:
    """§2.3-7 "비워 두기" — 나눈 뒤 주문서에서 더한 품목은 빈 칸(→ §2.3-4 '시공자 없음'에 센다)."""
    oid = _order()
    _quiet_form_side_effects(monkeypatch)
    _login(client)
    items = [_item("2400", U1), _item("2100", U2), _item("1500")]
    assert _form_put(client, oid, shipment={"construction_workers": ["가짜박성호"]}, items=items).status_code == 200
    sd = _sd(oid)
    new_uid = sd["items"][2]["uid"]
    assert sd["shipment"]["item_workers"] == {**SPLIT, new_uid: []}
    order = db_session.get(Order, oid)
    assert judge_order(order, _d(1), {}).empty_items == 1


# --------------------------------------------------------------------------- #
# AS 탭 칸 저장(§5.4 — 안전 규칙)
# --------------------------------------------------------------------------- #
def _field(client, oid: int, value):
    return client.post("/api/update_order_field", json={"order_id": oid, "field": "construction_workers", "value": value})


def test_as_tab_same_list_keeps_items_and_other_list_uses_safety_rule(client) -> None:
    oid = _order()
    _login(client)
    assert _field(client, oid, ["가짜최동욱", "가짜박성호"]).status_code == 200
    assert _sd(oid)["shipment"]["item_workers"] == SPLIT
    assert _field(client, oid, ["가짜최동욱", "가짜행거외주"]).status_code == 200
    shipment = _sd(oid)["shipment"]
    # 뺀 이름(가짜박성호)은 모든 품목에서, 넣은 외주 이름은 첫 품목에(그 품목의 우리 시공자는 이미 빠짐)
    assert shipment["item_workers"] == {U1: ["가짜행거외주"], U2: ["가짜최동욱"]}
    assert shipment["construction_workers"] == ["가짜행거외주", "가짜최동욱"]


# --------------------------------------------------------------------------- #
# AS 접수 · 접수 취소(§5.4)
# --------------------------------------------------------------------------- #
def test_as_register_clears_items_too_and_cancel_puts_both_back(client) -> None:
    oid = _order(stage="CS")
    _login(client)
    _register(client, oid)
    sd = _sd(oid)
    assert sd["shipment"]["construction_workers"] == [] and "item_workers" not in sd["shipment"]
    prior = sd["as_lifecycle"]["cycles"][0]["pre_register"]
    assert prior["item_workers"] == {"before": SPLIT, "after": None}
    assert _cancel(client, oid).status_code == 200
    shipment = _sd(oid)["shipment"]
    assert shipment["item_workers"] == SPLIT and shipment["construction_workers"] == ["가짜박성호", "가짜최동욱"]


def test_as_cancel_does_not_overwrite_workers_set_after_register(client) -> None:
    """대조군: 접수 뒤에 누가 시공자를 다시 정했으면 취소가 둘 다 건드리지 않는다."""
    oid = _order(stage="CS")
    _login(client)
    _register(client, oid)
    assert _field(client, oid, ["가짜AS기사"]).status_code == 200
    assert _cancel(client, oid).status_code == 200
    shipment = _sd(oid)["shipment"]
    assert shipment["construction_workers"] == ["가짜AS기사"] and "item_workers" not in shipment


# --------------------------------------------------------------------------- #
# 확정 뒤 품목 취소(§5.4 마지막 줄)
# --------------------------------------------------------------------------- #
def test_item_cancel_drops_cancelled_item_from_items_and_order_list(client) -> None:
    oid = _order(drawing_status="CONFIRMED", split={U1: ["가짜박성호"], U2: ["가짜최동욱"]})
    _login(client)
    res = client.post(f"/api/orders/{oid}/items/{U2}/cancel", json={"reason": "customer_change", "note": ""})
    assert res.status_code == 200, res.get_data(as_text=True)
    shipment = _sd(oid)["shipment"]
    # 남은 품목이 하나라 모두 같은 목록 — 품목 칸은 지워지고 합친 목록에서 취소 품목 이름이 빠진다
    assert "item_workers" not in shipment and shipment["construction_workers"] == ["가짜박성호"]
