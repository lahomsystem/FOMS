"""설치 시공비 2-A — 줄 입력 저장 · 거리 직접 넣기 API(설계서 §5.2.3 · §5.3.2).

- 까닭 없는 직접 고침 · 시공비 없음 확정 · 무효로 돌리기 · 거리 직접 넣기는 거절한다.
- 운임 · 5자 채움 고침 · AS 방문 확정 · 시공비 없음 확정 · 추가 금액이 저장되고 감사 칸이 찬다.
- 0 보다 작은 금액 거절. 같은 자리 살아 있는 고침이 있으면 409.
- ``replaces`` 는 앞 행 무효와 새 행이 한 트랜잭션 — 새 행이 거절되면 앞 행이 산다.
- 마감된 달은 넣기 · 무효 · 바꾸기 모두 409, 그리고 설정 줄 잠금이 마감 확인보다 먼저다.
- 빈 칸이 부분 유일 색인을 비껴가지 않게 하는 칸 규칙(CHECK) 둘.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

from db import db_session
from foms.services.installer_pay import entries as entries_mod
from foms.services.installer_pay.distance import origin_from_settings
from models import InstallerPayDistance, InstallerPayEntry, InstallerPayStatement, Order, SecurityLog
from tests.domains.test_auth_finance import _login, _make_user

URL = "/api/installer-pay"
DAY = "2031-03-05"
MONTH = "2031-03"
ORIGIN = {"address": "본사 어딘가", "lat": 37.1, "lng": 127.1}
PAY_SETTINGS = {
    "price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": 1_000}}],
    "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
    "workers": [{"name": "가가", "aliases": [], "tax_type": "NONE"}],
    "origin": ORIGIN,
}
SNAP = {"item_name": "붙박이장", "item_units": "3"}   # 넣을 때의 품목 이름 · 자수(품목 고침 · 시공비 없음 확정에 꼭)
ALLOWED = [("ADMIN", None), ("MANAGER", "ACCOUNTING"), ("STAFF", "ACCOUNTING")]
DENIED = [("VIEWER", None), ("MANAGER", "CS"), ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION")]


def _client(app, role="ADMIN", team=None):
    user = _make_user(role, team)
    client = app.test_client()
    _login(client, user)
    return client, user


@pytest.fixture
def ctx(app):
    """회계 계정 · 설정 줄이 있는 상태(잠글 줄이 있어야 한다) · 주문 하나."""
    client, user = _client(app)
    user_id = int(user.id)
    assert client.put(f"{URL}/settings", json={"base_version": 0, "settings": PAY_SETTINGS}).status_code == 200
    order = Order(received_date="2031-02-01", customer_name="손님", phone="010-0000-0000", address="서울 어딘가 1",
                  product="붙박이장", status="COMPLETED", is_erp_order=True, address_hash="a" * 64,
                  structured_data={"items": [{"product_name": "붙박이장"}]})
    db_session.add(order)
    db_session.commit()
    return client, SimpleNamespace(id=user_id), int(order.id)   # 요청이 끝나면 세션이 닫혀 user 가 떨어진다


def _item_override(order_id, amount=3_000, **kw):
    body = {"kind": "OVERRIDE", "override_target": "ITEM", "override_mode": "AMOUNT", "work_date": DAY,
            "worker_name": "가가", "order_id": order_id, "item_ref": "uid-1", "amount": amount, "reason": "현장 협의",
            "snapshot": dict(SNAP)}
    body.update(kw)
    return body


def _post(client, body):
    return client.post(f"{URL}/entries", json=body)


def _live(**filters):
    db_session.expire_all()
    return db_session.query(InstallerPayEntry).filter_by(voided_at=None, **filters).all()


def _close_month(month=MONTH, status="CLOSED"):
    db_session.add(InstallerPayStatement(month=month, worker_key="가가", worker_name="가가", status=status))
    db_session.commit()


# --------------------------------------------------------------------------- #
# 권한
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("role, team", DENIED)
def test_others_are_refused(app, ctx, role, team):
    _client_ctx, _user, order_id = ctx
    client, _ = _client(app, role, team)
    assert _post(client, _item_override(order_id)).status_code == 403
    assert client.post(f"{URL}/entries/1/void", json={"reason": "x"}).status_code == 403
    assert client.post(f"{URL}/distances/manual", json={"order_id": order_id, "km": 5, "reason": "x"}).status_code == 403
    assert db_session.query(InstallerPayEntry).count() == 0


@pytest.mark.parametrize("role, team", ALLOWED)
def test_accounting_and_admin_can_write(app, ctx, role, team):
    _c, _u, order_id = ctx
    client, _ = _client(app, role, team)
    assert _post(client, _item_override(order_id)).status_code == 201


# --------------------------------------------------------------------------- #
# 까닭 필수 · 모양 검사
# --------------------------------------------------------------------------- #
def test_override_dismiss_and_void_need_a_reason(ctx):
    client, _user, order_id = ctx
    for blank in ("", "   ", None):
        assert _post(client, _item_override(order_id, reason=blank)).status_code == 400
    dismiss = {"kind": "DISMISS", "work_date": DAY, "order_id": order_id, "item_ref": "uid-1",
               "issue_kind": "시공자 없음", "reason": ""}
    assert _post(client, dismiss).status_code == 400
    freight = {"kind": "OVERRIDE", "override_target": "FREIGHT", "work_date": DAY, "worker_name": "가가",
               "amount": 5_000}
    assert _post(client, freight).status_code == 400
    assert db_session.query(InstallerPayEntry).count() == 0

    made = _post(client, _item_override(order_id)).get_json()["data"]["entry"]["id"]
    for blank in ({}, {"reason": ""}, {"reason": "  "}):
        assert client.post(f"{URL}/entries/{made}/void", json=blank).status_code == 400
    assert len(_live()) == 1


def test_negative_and_bad_amounts_are_refused(ctx):
    client, _user, order_id = ctx
    for amount in (-1, "-500", 1.5, "abc", None, True):
        resp = _post(client, _item_override(order_id, amount=amount))
        assert resp.status_code == 400, amount
        assert resp.get_json()["success"] is False
    assert _post(client, {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "amount": -10}).status_code == 400
    assert _post(client, _item_override(order_id, override_mode="RATE_UNITS", override_units=2,
                                        override_rate=-1)).status_code == 400
    assert db_session.query(InstallerPayEntry).count() == 0


def test_bad_kind_date_and_missing_order_are_refused(ctx):
    client, _user, order_id = ctx
    assert _post(client, {"kind": "NOPE", "work_date": DAY}).status_code == 400
    assert _post(client, _item_override(order_id, work_date="2031-13-01")).status_code == 400
    assert _post(client, _item_override(order_id, worker_name="")).status_code == 400
    assert _post(client, _item_override(order_id, item_ref="")).status_code == 400
    assert _post(client, _item_override(999_999)).status_code == 404
    assert client.post(f"{URL}/entries", data="not json").status_code == 400


# --------------------------------------------------------------------------- #
# 저장
# --------------------------------------------------------------------------- #
def test_freight_and_fill_overrides_are_day_values(ctx):
    client, user, order_id = ctx
    for target in ("FREIGHT", "FILL"):
        # 주문 · 품목을 같이 보내도 하루 값이라 비운다
        resp = _post(client, {"kind": "OVERRIDE", "override_target": target, "work_date": DAY, "worker_name": " 가가 ",
                              "amount": 5_000, "reason": "협의", "order_id": order_id, "item_ref": "uid-1"})
        assert resp.status_code == 201, resp.get_json()
        entry = resp.get_json()["data"]["entry"]
        assert (entry["order_id"], entry["item_ref"], entry["worker_key"], entry["worker_name"]) == (
            None, None, "가가", "가가")
    rows = {r.override_target: r for r in _live(kind="OVERRIDE")}
    assert set(rows) == {"FREIGHT", "FILL"}
    assert all(r.override_mode == "AMOUNT" and r.amount == 5_000 for r in rows.values())
    bad = _post(client, {"kind": "OVERRIDE", "override_target": "FILL", "override_mode": "RATE_UNITS",
                         "work_date": "2031-03-06", "worker_name": "가가", "override_units": 1, "override_rate": 1,
                         "reason": "x"})
    assert bad.status_code == 400
    # 같은 날 · 같은 사람 · 같은 대상의 살아 있는 고침은 하나뿐
    dup = _post(client, {"kind": "OVERRIDE", "override_target": "FREIGHT", "work_date": DAY, "worker_name": "가가",
                         "amount": 1_000, "reason": "또"})
    assert dup.status_code == 409


def test_item_override_rate_units_and_amount(ctx):
    client, _user, order_id = ctx
    resp = _post(client, _item_override(order_id, override_mode="RATE_UNITS", override_units="2.5",
                                        override_rate=2_000, amount=None, auto_amount=1_000))
    assert resp.status_code == 201, resp.get_json()
    row = _live(kind="OVERRIDE")[0]
    assert (row.override_mode, float(row.override_units), row.override_rate, row.amount, row.auto_amount) == (
        "RATE_UNITS", 2.5, 2_000, 5_000, 1_000)
    assert _post(client, _item_override(order_id, amount=7_000)).status_code == 409   # 같은 줄에 둘째 고침


def test_item_override_keeps_item_snapshot(ctx):
    """고칠 때의 품목 이름 · 자수를 남겨야 뒤에 품목이 바뀌었을 때 '짝을 잃은 고침'으로 잡힌다."""
    client, _user, order_id = ctx
    body = _item_override(order_id, snapshot={"item_name": "붙박이장", "item_units": "3"})
    assert _post(client, body).status_code == 201
    assert _live(kind="OVERRIDE")[0].snapshot == {"item_name": "붙박이장", "item_units": "3.00"}


def test_as_visit_dismiss_and_extra_are_saved(ctx):
    client, _user, order_id = ctx
    as_visit = {"kind": "AS_VISIT", "work_date": DAY, "order_id": order_id, "worker_name": "가가",
                "slot_worker": "나나", "as_item_key": "as_basic"}
    assert _post(client, as_visit).status_code == 201
    assert _post(client, as_visit).status_code == 409
    direct = dict(as_visit, worker_name="다다", as_item_key=None, amount=4_000)
    assert _post(client, direct).status_code == 409    # 같은 AS 줄('나나')은 기사님 이름이 달라도 확정 하나뿐
    direct["slot_worker"] = "마마"
    assert _post(client, direct).status_code == 201
    assert _post(client, dict(direct, worker_name="라라", amount=None)).status_code == 400   # 금액도 항목도 없음
    rows = {r.worker_key: r for r in _live(kind="AS_VISIT")}
    assert (rows["가가"].as_item_key, rows["가가"].snapshot["slot_worker"]) == ("as_basic", "나나")
    assert (rows["다다"].as_item_key, rows["다다"].amount) == (None, 4_000)

    dismiss = {"kind": "DISMISS", "work_date": DAY, "order_id": order_id, "item_ref": "uid-1",
               "issue_kind": "자수 0", "reason": "시공비 없는 품목", "snapshot": {"item_name": "붙박이장", "item_units": 0}}
    assert _post(client, dismiss).status_code == 201
    assert _post(client, dismiss).status_code == 409
    assert _post(client, dict(dismiss, issue_kind="엉뚱")).status_code == 400
    assert _post(client, dict(dismiss, item_ref="")).status_code == 400
    row = _live(kind="DISMISS")[0]
    assert (row.issue_kind, row.snapshot["item_name"], row.amount) == ("자수 0", "붙박이장", 0)

    extra = {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "extra_key": "ladder", "qty": 2,
             "unit_price": 5_000}
    assert _post(client, extra).status_code == 201
    assert _post(client, dict(extra, amount=999)).status_code == 201     # 같은 추가 금액을 또 넣을 수 있다
    assert sorted(r.amount for r in _live(kind="EXTRA")) == [999, 10_000]


def test_audit_columns_are_filled(ctx):
    client, user, order_id = ctx
    entry_id = _post(client, _item_override(order_id)).get_json()["data"]["entry"]["id"]
    row = db_session.get(InstallerPayEntry, entry_id)
    assert row.created_by_user_id == user.id and row.created_at is not None
    assert row.voided_by_user_id is None and row.voided_at is None
    resp = client.post(f"{URL}/entries/{entry_id}/void", json={"reason": "잘못 넣음"})
    assert resp.status_code == 200 and resp.get_json()["data"]["entry"]["voided"] is True
    db_session.expire_all()
    row = db_session.get(InstallerPayEntry, entry_id)
    assert row.voided_by_user_id == user.id and isinstance(row.voided_at, datetime)
    logs = {log.action: log for log in db_session.query(SecurityLog).filter(
        SecurityLog.action.like("INSTALLER_PAY_ENTRY_%"))}
    assert logs["INSTALLER_PAY_ENTRY_CREATED"].user_id == user.id
    assert logs["INSTALLER_PAY_ENTRY_VOIDED"].detail["reason"] == "잘못 넣음"
    assert client.post(f"{URL}/entries/{entry_id}/void", json={"reason": "또"}).status_code == 409
    assert client.post(f"{URL}/entries/999999/void", json={"reason": "없음"}).status_code == 404
    # 무효로 돌린 자리는 새 고침을 다시 받는다
    assert _post(client, _item_override(order_id, amount=4_000)).status_code == 201


# --------------------------------------------------------------------------- #
# replaces — 한 트랜잭션
# --------------------------------------------------------------------------- #
def test_replaces_voids_old_and_inserts_new_together(ctx):
    client, user, order_id = ctx
    old_id = _post(client, _item_override(order_id, amount=3_000)).get_json()["data"]["entry"]["id"]
    resp = _post(client, dict(_item_override(order_id, amount=3_500), replaces=old_id))
    assert resp.status_code == 201, resp.get_json()
    data = resp.get_json()["data"]
    assert data["voided"]["id"] == old_id and data["entry"]["id"] != old_id
    db_session.expire_all()
    old = db_session.get(InstallerPayEntry, old_id)
    assert old.voided_at is not None and old.voided_by_user_id == user.id and old.amount == 3_000
    assert [r.amount for r in _live(kind="OVERRIDE")] == [3_500]
    # 이미 무효가 된 행은 다시 바꿀 수 없다
    assert _post(client, dict(_item_override(order_id, amount=1), replaces=old_id)).status_code == 409
    assert _post(client, dict(_item_override(order_id, amount=1), replaces=999_999)).status_code == 404
    assert _post(client, dict(_item_override(order_id, amount=1), replaces="x")).status_code == 400
    assert _post(client, dict(_item_override(order_id, amount=1), replaces=-1)).status_code == 400


def test_replaces_keeps_old_row_when_new_row_fails(ctx):
    client, _user, order_id = ctx
    first = _post(client, _item_override(order_id, item_ref="uid-1")).get_json()["data"]["entry"]["id"]
    _post(client, _item_override(order_id, item_ref="uid-2"))
    # 첫 행을 둘째 행의 자리로 옮기려 하면 새 행이 유일 색인에 걸린다 → 전부 되돌아가야 한다
    resp = _post(client, dict(_item_override(order_id, item_ref="uid-2", amount=9_000), replaces=first))
    assert resp.status_code == 409
    assert sorted(r.item_ref for r in _live(kind="OVERRIDE")) == ["uid-1", "uid-2"]
    assert db_session.get(InstallerPayEntry, first).voided_at is None
    # 검사에서 거절되는 새 행도 앞 행을 건드리지 않는다
    resp = _post(client, dict(_item_override(order_id, amount=-5), replaces=first))
    assert resp.status_code == 400
    db_session.expire_all()
    assert db_session.get(InstallerPayEntry, first).voided_at is None
    # 종류가 다른 것으로 바꾸기도 거절
    other = {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "amount": 1_000, "replaces": first}
    assert _post(client, other).status_code == 400


# --------------------------------------------------------------------------- #
# 마감된 달 · 잠금 차례
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("status", ["CLOSED", "PAID"])
def test_closed_month_refuses_create_replace_and_void(ctx, status):
    client, _user, order_id = ctx
    live = _post(client, _item_override(order_id)).get_json()["data"]["entry"]["id"]
    _close_month(status=status)
    assert _post(client, _item_override(order_id, item_ref="uid-9")).status_code == 409
    assert _post(client, dict(_item_override(order_id, amount=1), replaces=live)).status_code == 409
    assert client.post(f"{URL}/entries/{live}/void", json={"reason": "되돌림"}).status_code == 409
    assert [r.id for r in _live(kind="OVERRIDE")] == [live]
    # 다른 달은 그대로 받는다
    assert _post(client, _item_override(order_id, work_date="2031-04-05")).status_code == 201
    # 열린 명세(OPEN)는 닫힌 달이 아니다
    db_session.query(InstallerPayStatement).update({"status": "OPEN"})
    db_session.commit()
    assert _post(client, _item_override(order_id, item_ref="uid-9")).status_code == 201


def test_settings_row_is_locked_before_closed_check(ctx, monkeypatch):
    client, _user, order_id = ctx
    calls: list[str] = []
    real_lock, real_closed = entries_mod.load_settings_locked, entries_mod.is_month_closed

    def lock(db):
        calls.append("lock")
        return real_lock(db)

    def closed(db, month):
        calls.append("closed")
        return real_closed(db, month)

    monkeypatch.setattr(entries_mod, "load_settings_locked", lock)
    monkeypatch.setattr(entries_mod, "is_month_closed", closed)
    live = _post(client, _item_override(order_id)).get_json()["data"]["entry"]["id"]
    assert calls[:2] == ["lock", "closed"]
    calls.clear()
    assert client.post(f"{URL}/entries/{live}/void", json={"reason": "되돌림"}).status_code == 200
    assert calls[:2] == ["lock", "closed"]
    # 마감 판정을 가짜로 바꿔도 거절된다(마감 표지를 한 함수에서만 본다)
    monkeypatch.setattr(entries_mod, "is_month_closed", lambda db, month: True)
    assert _post(client, _item_override(order_id, item_ref="uid-3")).status_code == 409


# --------------------------------------------------------------------------- #
# 칸 규칙(CHECK) — 빈 칸이 부분 유일 색인을 비껴가지 못하게
# --------------------------------------------------------------------------- #
def _raw(user_id, **kw):
    base = dict(kind="OVERRIDE", override_target="FILL", work_date=datetime(2031, 3, 5).date(), amount=1,
                created_by_user_id=user_id)
    base.update(kw)
    return InstallerPayEntry(**base)


@pytest.mark.parametrize("fields", [
    dict(kind="OVERRIDE", override_target="FILL", worker_key=None),
    dict(kind="OVERRIDE", override_target="FREIGHT", worker_key=None),
    dict(kind="DISMISS", override_target=None, issue_kind="자수 0", order_id=None, item_ref="x"),
    dict(kind="DISMISS", override_target=None, issue_kind="자수 0", order_id=1, item_ref=None),
])
def test_check_constraints_refuse_blank_index_keys(ctx, fields):
    _client_ctx, user, _order_id = ctx
    db_session.add(_raw(user.id, **fields))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_check_constraints_accept_good_rows(ctx):
    _client_ctx, user, order_id = ctx
    db_session.add(_raw(user.id, worker_key="가가"))
    db_session.add(_raw(user.id, kind="DISMISS", override_target=None, issue_kind="자수 0", order_id=order_id,
                        item_ref="uid-1"))
    db_session.commit()


# --------------------------------------------------------------------------- #
# 거리 직접 넣기
# --------------------------------------------------------------------------- #
def test_manual_distance_needs_reason_and_keeps_previous_value(ctx):
    client, user, order_id = ctx
    key = origin_from_settings({"origin": ORIGIN})[0]
    db_session.add(InstallerPayDistance(origin_key=key, address_hash="a" * 64, distance_m=12_000, status="OK"))
    db_session.commit()
    url = f"{URL}/distances/manual"
    assert client.post(url, json={"order_id": order_id, "km": 20.5, "reason": ""}).status_code == 400
    assert client.post(url, json={"order_id": order_id, "km": -1, "reason": "측정 오류"}).status_code == 400
    assert client.post(url, json={"order_id": order_id, "km": "abc", "reason": "측정 오류"}).status_code == 400
    assert client.post(url, json={"order_id": 999_999, "km": 3, "reason": "x"}).status_code == 404
    row = db_session.query(InstallerPayDistance).one()
    assert (row.status, row.manual_km) == ("OK", None)

    resp = client.post(url, json={"order_id": order_id, "km": 20.5, "reason": "고객이 알려 준 길"})
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["data"] == {"order_id": order_id, "km": "20.5", "previous_km": "12.0"}
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).one()
    assert (row.status, float(row.manual_km), row.manual_by_user_id, row.manual_reason, row.prev_distance_m,
            row.distance_m) == ("MANUAL", 20.5, user.id, "고객이 알려 준 길", 12_000, 12_000)
    # 다시 넣으면 앞의 직접 값이 앞 값으로 남는다
    assert client.post(url, json={"order_id": order_id, "km": 30, "reason": "다시 확인"}).status_code == 200
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).one()
    assert (float(row.manual_km), row.prev_distance_m) == (30.0, 20_500)
    log = db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_DISTANCE_MANUAL").first()
    assert log is not None and log.user_id == user.id


def test_manual_distance_creates_row_and_checks_prerequisites(ctx):
    client, _user, order_id = ctx
    url = f"{URL}/distances/manual"
    resp = client.post(url, json={"order_id": order_id, "km": 8, "reason": "처음 넣음"})
    assert resp.status_code == 200 and resp.get_json()["data"]["previous_km"] is None
    row = db_session.query(InstallerPayDistance).one()
    assert (row.status, float(row.manual_km), row.prev_distance_m, row.address_hash) == ("MANUAL", 8.0, None, "a" * 64)
    # 주소 지문이 없는 주문은 넣을 수 없다
    bare = Order(received_date="2031-02-01", customer_name="무주소", phone="010-0000-0000", address="",
                 product="붙박이장", status="COMPLETED", is_erp_order=True, structured_data={})
    db_session.add(bare)
    db_session.commit()
    assert client.post(url, json={"order_id": bare.id, "km": 8, "reason": "x"}).status_code == 400
