"""설치 시공비 3-A — 확인 끝 · 마감 · 마감 풀기 · 돈 드림(설계서 §5.2.4 · §5.3 · §5.7.4).

- 다 확인해야 마감한다. 확인 필요가 남으면 확인 끝도 마감도 막힌다.
- 확인한 뒤 내용이 바뀌면(합계가 그대로여도) 확인 끝이 풀린다. 낡은 지문으로 누르면 409.
- 마감 뒤에는 사본만 읽는다 — 단가표 · 주문이 바뀌어도 숫자가 그대로, 줄 입력은 거절.
- 두 번째 마감은 거절(잠금 → 마감 확인 차례). 마감 풀기는 관리자만 · 까닭 필수 · 돈 드림 뒤 거절.
- 돈 드림은 누른 사람 · 시각이 남고, 되돌리기는 관리자만 · 까닭 필수.
- 세금(3.3% · 부가세)이 사본에 굳은 값과 같다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다. 출고 설정 · 거리 읽기 · 오늘 날짜는 가짜로 바꿔 끼운다.
조정 줄 시험은 ``test_installer_pay_adjust.py``.
"""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services import datetime_kst
from foms.services.installer_pay import closing as closing_mod
from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.days import tax_breakdown
from foms.services.installer_pay.statements import person_fingerprint
from models import InstallerPayStatement, Order, SecurityLog
from tests.domains.test_auth_finance import _login, _make_user

URL = "/api/installer-pay"
MONTH = "2031-03"
DAY = "2031-03-05"
TODAY = date(2031, 4, 2)
RATE = 1_000

ALLOWED = [("ADMIN", None), ("MANAGER", "ACCOUNTING"), ("STAFF", "ACCOUNTING")]
DENIED = [("VIEWER", None), ("MANAGER", "CS"), ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION")]


def settings_payload(rate=RATE, *, user_id=None):
    return {
        "phone_level": "all",   # 처음 값은 안 보임 — 폰 시험을 위해 켜 둔다
        "price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": rate}}],
        "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
        "workers": [{"name": "가가", "aliases": [], "tax_type": "NONE", "user_id": user_id},
                    {"name": "나나", "aliases": [], "tax_type": "WITHHOLD_3_3"},
                    {"name": "라라", "aliases": [], "tax_type": "VAT_10"}],
    }


class _Reading:
    def __init__(self, meters):
        self.meters, self.source, self.reason, self.previous_m = meters, "MEMORY", "", None


@pytest.fixture
def fakes(monkeypatch):
    """출고 설정 · 거리 읽기 · 오늘을 가짜로."""
    monkeypatch.setattr(mv, "_default_shipment_settings",
                        lambda: {"construction_workers": ["가가", "나나", "라라"], "as_technicians": []})
    monkeypatch.setattr(mv, "_default_distance_reader",
                        lambda db, orders, origin_key: {o.id: _Reading(5_000) for o in orders})
    today = {"value": TODAY}
    monkeypatch.setattr(datetime_kst, "get_today_kst", lambda: today["value"])
    return today


def _client(app, role="ADMIN", team="CONSTRUCTION"):
    user = _make_user(role, team)
    client = app.test_client()
    _login(client, user)
    return client, SimpleNamespace(id=int(user.id))


def _order(name="손님", *, day=DAY, workers=("가가",), width="3000") -> int:
    sd = {"items": [{"product_name": "붙박이장", "spec_width": width}],
          "schedule": {"construction": {"date": day}},
          "shipment": {"construction_workers": list(workers)}}
    order = Order(received_date="2031-02-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 1",
                  product="붙박이장", status="COMPLETED", is_erp_order=True, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return int(order.id)


@pytest.fixture
def ctx(app, fakes):
    """관리자 계정 · 설정(가가 계정은 관리자) · 3월 주문 셋(가가 · 나나 · 라라)."""
    client, user = _client(app)
    resp = client.put(f"{URL}/settings", json={"base_version": 0, "settings": settings_payload(user_id=user.id)})
    assert resp.status_code == 200, resp.get_json()
    orders = [_order("하나", workers=("가가",)), _order("둘", workers=("나나",)), _order("셋", workers=("라라",))]
    return SimpleNamespace(client=client, user=user, orders=orders, today=fakes)


def _view(client, month=MONTH):
    resp = client.get(f"{URL}/month?month={month}")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _person(view, key):
    return next(p for p in view["people"] if p["worker_key"] == key)


def _check(client, key, fingerprint, checked=True, month=MONTH):
    return client.put(f"{URL}/checks", json={"month": month, "worker_key": key, "checked": checked,
                                             "fingerprint": fingerprint})


def _check_all(client, month=MONTH):
    for p in _view(client, month)["people"]:
        resp = _check(client, p["worker_key"], p["fingerprint"], month=month)
        assert resp.status_code == 200, resp.get_json()


def _close(client, month=MONTH):
    return client.post(f"{URL}/closings", json={"month": month})


def _statements(month=MONTH):
    """명세 행을 값으로 떠 온다(요청이 끝나면 세션이 닫혀 행이 떨어지므로)."""
    db_session.expire_all()
    cols = [c.name for c in InstallerPayStatement.__table__.columns]
    return {s.worker_key: SimpleNamespace(**{c: getattr(s, c) for c in cols})
            for s in db_session.query(InstallerPayStatement).filter_by(month=month).all()}


def _extra(client, worker="가가", amount=500, day=DAY):
    return client.post(f"{URL}/entries", json={"kind": "EXTRA", "work_date": day, "worker_name": worker,
                                               "amount": amount, "extra_key": "기타", "reason": "현장 협의"})


# --------------------------------------------------------------------------- #
# 권한
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("role, team", DENIED)
def test_others_are_refused_everywhere(app, ctx, role, team):
    client, _ = _client(app, role, team)
    assert _check(client, "가가", "x").status_code == 403
    assert client.get(f"{URL}/closings/preview?month={MONTH}").status_code == 403
    assert _close(client).status_code == 403
    assert client.post(f"{URL}/closings/{MONTH}/reopen", json={"reason": "x"}).status_code == 403
    assert client.post(f"{URL}/statements/1/paid").status_code == 403
    assert client.post(f"{URL}/statements/1/paid/undo", json={"reason": "x"}).status_code == 403
    assert db_session.query(InstallerPayStatement).count() == 0


@pytest.mark.parametrize("role, team", ALLOWED)
def test_accounting_and_admin_can_check_and_close(app, ctx, role, team):
    client, _ = _client(app, role, team)
    _check_all(client)
    assert _close(client).status_code == 201


# --------------------------------------------------------------------------- #
# 확인 끝
# --------------------------------------------------------------------------- #
def test_close_needs_everyone_checked(ctx):
    client = ctx.client
    view = _view(client)
    assert {p["worker_key"] for p in view["people"]} == {"가가", "나나", "라라"}
    assert view["closing"]["can_close"] is False and view["closing"]["checked"] == 0
    first = view["people"][0]
    assert _check(client, first["worker_key"], first["fingerprint"]).status_code == 200
    resp = _close(client)
    assert resp.status_code == 409
    codes = {b["code"] for b in resp.get_json()["data"]["closing"]["blocked"]}
    assert codes == {"NOT_CHECKED"}
    assert "2명" in resp.get_json()["error"]
    assert not any(s.status != "OPEN" for s in _statements().values())

    _check_all(client)
    view = _view(client)
    assert view["closing"] == {**view["closing"], "people": 3, "checked": 3, "can_close": True, "blocked": []}
    resp = _close(client)
    assert resp.status_code == 201, resp.get_json()
    rows = _statements()
    assert {k: r.status for k, r in rows.items()} == {"가가": "CLOSED", "나나": "CLOSED", "라라": "CLOSED"}
    assert rows["가가"].user_id == ctx.user.id and rows["나나"].user_id is None   # 폰 명세서 계정이 굳는다
    assert rows["가가"].closed_by_user_id == ctx.user.id and rows["가가"].settings_version == 1
    log = db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_CLOSED").one()
    assert log.user_id == ctx.user.id


def test_month_must_be_over_before_closing(ctx):
    ctx.today["value"] = date(2031, 3, 31)
    _check_all(ctx.client)
    resp = _close(ctx.client)
    assert resp.status_code == 409
    assert {b["code"] for b in resp.get_json()["data"]["closing"]["blocked"]} == {"NOT_OVER"}


def test_open_checks_block_check_and_close(ctx):
    _order("담당 없음", workers=())   # 시공자가 없는 품목 → 확인 필요(사람 없는 줄)
    view = _view(ctx.client)
    assert view["summary"]["checks"] >= 1
    _check_all(ctx.client)   # 사람마다 확인 필요는 없으니 확인 끝은 눌린다
    resp = _close(ctx.client)
    assert resp.status_code == 409
    assert "CHECKS_LEFT" in {b["code"] for b in resp.get_json()["data"]["closing"]["blocked"]}


def test_person_with_checks_cannot_be_checked(app, fakes):
    client, _ = _client(app)
    payload = settings_payload()
    payload["workers"] = payload["workers"][1:]   # 가가는 지급 방식이 없다 → 확인 필요
    assert client.put(f"{URL}/settings", json={"base_version": 0, "settings": payload}).status_code == 200
    _order("하나", workers=("가가",))
    p = _person(_view(client), "가가")
    assert p["can_check"] is False
    resp = _check(client, "가가", p["fingerprint"])
    assert resp.status_code == 409
    assert _statements() == {}


def test_changed_lines_release_the_check(ctx):
    client = ctx.client
    _check_all(client)
    before = _person(_view(client), "가가")
    assert before["checked"] is True and before["check_stale"] is False
    assert _extra(client, "가가", 500).status_code == 201
    after = _person(_view(client), "가가")
    assert after["fingerprint"] != before["fingerprint"]
    assert after["checked"] is False and after["check_stale"] is True
    assert _person(_view(client), "나나")["checked"] is True   # 다른 사람은 그대로
    assert _close(client).status_code == 409
    # 낡은 지문으로 다시 누르면 409 와 지금 지문
    resp = _check(client, "가가", before["fingerprint"])
    assert resp.status_code == 409 and resp.get_json()["data"]["fingerprint"] == after["fingerprint"]
    assert _check(client, "가가", after["fingerprint"]).status_code == 200
    assert _close(client).status_code == 201


def test_fingerprint_changes_even_when_total_stays():
    def person(a, b):
        return {"worker_key": "가가", "tax_type": "NONE", "adjustments": [], "days": [{
            "day": DAY, "fill": 0, "freight": 0, "far_km": 5, "extras_total": 0, "as_lines": [], "extras": [],
            "lines": [{"order_id": 1, "item_ref": "u1", "item_name": "장", "units": 3, "unit_price": 1, "amount": a,
                       "checks": []},
                      {"order_id": 2, "item_ref": "u2", "item_name": "장", "units": 3, "unit_price": 1, "amount": b,
                       "checks": []}]}]}

    assert person_fingerprint(person(10_000, 20_000)) == person_fingerprint(person(10_000, 20_000))
    assert person_fingerprint(person(10_000, 20_000)) != person_fingerprint(person(20_000, 10_000))


def test_uncheck_turns_the_check_off(ctx):
    client = ctx.client
    p = _person(_view(client), "가가")
    assert _check(client, "가가", p["fingerprint"]).status_code == 200
    resp = _check(client, "가가", None, checked=False)
    assert resp.status_code == 200 and resp.get_json()["data"]["checked"] is False
    assert _person(_view(client), "가가")["checked"] is False
    assert _check(client, "가가", p["fingerprint"], checked="yes").status_code == 400
    assert _check(client, "없는 사람", p["fingerprint"]).status_code == 404


# --------------------------------------------------------------------------- #
# 마감 뒤에는 사본만
# --------------------------------------------------------------------------- #
def _closed_month(ctx):
    _check_all(ctx.client)
    resp = _close(ctx.client)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]


def test_numbers_stay_after_rates_and_orders_change(ctx):
    client = ctx.client
    open_view = _view(client)
    _closed_month(ctx)
    closed = _view(client)
    assert closed["closed"] is True and closed["checks"] == []
    assert closed["summary"]["total"] == open_view["summary"]["total"]
    for p in open_view["people"]:
        q = _person(closed, p["worker_key"])
        assert set(p) <= set(q)   # 열린 달과 같은 모양(엑셀 · 화면이 그대로 읽는다)
        assert (q["total"], q["pay"], q["tax"], q["days"]) == (p["total"], p["pay"], p["tax"], p["days"])
        assert q["status"] == "CLOSED" and q["paid"] is False and q["statement_id"]

    # 단가를 바꾸고 주문 품목을 늘리고 새 주문을 넣어도 그대로
    assert client.put(f"{URL}/settings", json={"base_version": 1, "settings": settings_payload(9_000)}).status_code == 200
    order = db_session.get(Order, ctx.orders[0])
    sd = dict(order.structured_data)
    sd["items"] = [*sd["items"], {"product_name": "붙박이장", "spec_width": "6000"}]
    order.structured_data = sd
    db_session.commit()
    _order("넷", workers=("가가",))
    again = _view(client)
    assert again["summary"] == closed["summary"]
    assert [(p["worker_key"], p["total"], p["days"]) for p in again["people"]] == \
           [(p["worker_key"], p["total"], p["days"]) for p in closed["people"]]
    # 사람 · 날 거르기도 사본에서
    only = client.get(f"{URL}/month?month={MONTH}&worker=가가&day={DAY}").get_json()["data"]
    assert [p["worker_key"] for p in only["people"]] == ["가가"] and only["closed"] is True


def test_old_snapshot_gets_filled_units_and_customer(ctx):
    """새 칸이 없던 때 굳힌 사본도 돌려줄 때 자수(최소 5자 포함) · 고객 칸 · 합계 · 기록 칸을 채워 준다."""
    assert _extra(ctx.client, "가가", 700).status_code == 201
    open_view = _view(ctx.client)
    _closed_month(ctx)
    db_session.expire_all()
    day_keys = ("units_filled", "total", "fill_override_record", "freight_override_record")
    line_keys = ("customer_name", "address", "total", "extra_entry_ids", "override_record")
    extra_keys = ("label", "qty", "created_by", "created_at")

    def bare(items, keys):
        return [{k: v for k, v in x.items() if k not in keys} for x in items or []]

    for row in db_session.query(InstallerPayStatement).filter_by(month=MONTH).all():
        old = {k: v for k, v in row.lines.items() if k != "units_filled"}
        old["days"] = [{**{k: v for k, v in d.items() if k not in day_keys},
                        "lines": bare(d.get("lines"), line_keys), "as_lines": bare(d.get("as_lines"), line_keys),
                        "extras": bare(d.get("extras"), extra_keys)} for d in row.lines.get("days") or []]
        row.lines = old
    db_session.commit()
    closed = _view(ctx.client)
    for p in open_view["people"]:
        q = _person(closed, p["worker_key"])
        assert q["units_filled"] == p["units_filled"] and q["days"] == p["days"]
    first = _person(closed, "가가")["days"][0]["lines"][0]
    assert (first["customer_name"], first["address"]) == ("하나", "서울 어딘가 1")
    assert closed["summary"]["units_filled"] == open_view["summary"]["units_filled"]
    extra = _person(closed, "가가")["days"][0]["extras"][0]
    assert (extra["label"], extra["amount"]) == ("기타", 700) and extra["created_by"]


def test_entries_refused_in_closed_month(ctx):
    _closed_month(ctx)
    resp = _extra(ctx.client, "가가", 700)
    assert resp.status_code == 409
    assert _check(ctx.client, "가가", "x").status_code == 409


def test_second_close_is_refused(ctx):
    _closed_month(ctx)
    resp = _close(ctx.client)
    assert resp.status_code == 409 and "이미 마감" in resp.get_json()["error"]
    assert db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_CLOSED").count() == 1


def test_close_locks_settings_before_closed_check(ctx, monkeypatch):
    """두 마감이 동시에 와도 한 번만 — 설정 줄을 먼저 잡고, 잡은 뒤에 마감됐는지 본다(줄 입력과 같은 차례)."""
    _check_all(ctx.client)
    calls: list[str] = []
    real_lock, real_closed, real_view = (closing_mod.load_settings_locked, closing_mod.is_month_closed,
                                         closing_mod._view)

    def lock(db):
        calls.append("lock")
        return real_lock(db)

    def closed(db, month):
        calls.append("closed")
        return real_closed(db, month)

    def view(db, month, today, **kw):
        calls.append("view")
        return real_view(db, month, today, **kw)

    monkeypatch.setattr(closing_mod, "load_settings_locked", lock)
    monkeypatch.setattr(closing_mod, "is_month_closed", closed)
    monkeypatch.setattr(closing_mod, "_view", view)
    assert _close(ctx.client).status_code == 201
    assert calls == ["lock", "closed", "view"]
    calls.clear()
    # 앞 요청이 잠금을 놓은 뒤 들어온 두 번째 요청은 마감 확인에서 멈춘다(다시 셈하지 않는다)
    assert _close(ctx.client).status_code == 409
    assert calls == ["lock", "closed"]


def test_bad_month_is_refused(ctx):
    assert _close(ctx.client, "2031-13").status_code == 400
    assert ctx.client.get(f"{URL}/closings/preview?month=nope").status_code == 400


def test_preview_shows_blocks_and_people(ctx):
    data = ctx.client.get(f"{URL}/closings/preview?month={MONTH}").get_json()["data"]
    assert data["closed"] is False and data["closing"]["can_close"] is False
    assert {p["worker_key"] for p in data["people"]} == {"가가", "나나", "라라"}
    assert {"fingerprint", "checked", "pay", "total", "status"} <= set(data["people"][0])


# --------------------------------------------------------------------------- #
# 세금
# --------------------------------------------------------------------------- #
def test_tax_in_snapshot_matches_tax_rules(ctx):
    assert _extra(ctx.client, "나나", 12_345).status_code == 201   # 10원 아래 버림이 드러나게
    _closed_month(ctx)
    rows = _statements()
    for key, tax_type in (("가가", "NONE"), ("나나", "WITHHOLD_3_3"), ("라라", "VAT_10")):
        row = rows[key]
        expect = tax_breakdown(int(row.gross), tax_type)
        assert row.tax_type == tax_type and row.gross > 0
        assert (row.tax_income, row.tax_local, row.vat, row.net) == \
               (expect["tax_income"], expect["tax_local"], expect["vat"], expect["net"])
        person = _person(_view(ctx.client), key)
        assert person["tax"] == expect and person["pay"] == expect["net"]
    assert rows["나나"].tax_income % 10 == 0 and rows["나나"].tax_income > 0
    assert rows["라라"].net == rows["라라"].gross + rows["라라"].vat


# --------------------------------------------------------------------------- #
# 마감 풀기 · 돈 드림
# --------------------------------------------------------------------------- #
def test_reopen_is_admin_only_and_needs_reason(app, ctx):
    _closed_month(ctx)
    accounting, _ = _client(app, "MANAGER", "ACCOUNTING")
    resp = accounting.post(f"{URL}/closings/{MONTH}/reopen", json={"reason": "틀린 줄"})
    assert resp.status_code == 403
    for blank in ("", "  ", None):
        assert ctx.client.post(f"{URL}/closings/{MONTH}/reopen", json={"reason": blank}).status_code == 400
    assert all(s.status == "CLOSED" for s in _statements().values())

    resp = ctx.client.post(f"{URL}/closings/{MONTH}/reopen", json={"reason": "틀린 줄"})
    assert resp.status_code == 200, resp.get_json()
    rows = _statements()
    assert all(s.status == "OPEN" and s.lines == [] and s.closed_at is None for s in rows.values())
    log = rows["가가"].reopen_log
    assert len(log) == 1 and log[0]["reason"] == "틀린 줄" and log[0]["by"] == ctx.user.id and log[0]["gross"] > 0
    view = _view(ctx.client)
    assert view["closed"] is False
    # 내용이 그대로면 확인 끝도 그대로 — 바로 다시 마감할 수 있다
    assert all(p["checked"] for p in view["people"]) and view["closing"]["can_close"] is True
    assert _close(ctx.client).status_code == 201
    assert ctx.client.post(f"{URL}/closings/2031-02/reopen", json={"reason": "x"}).status_code == 409


def test_paid_is_recorded_and_blocks_reopen(app, ctx):
    _closed_month(ctx)
    rows = _statements()
    accounting, acc_user = _client(app, "STAFF", "ACCOUNTING")
    resp = accounting.post(f"{URL}/statements/{rows['가가'].id}/paid")
    assert resp.status_code == 200, resp.get_json()
    data = resp.get_json()["data"]
    assert data["paid"] is True and data["status"] == "PAID" and data["paid_by_user_id"] == acc_user.id
    assert data["paid_at"]
    assert accounting.post(f"{URL}/statements/{rows['가가'].id}/paid").status_code == 409   # 두 번은 안 됨
    row = _statements()["가가"]
    assert row.paid_by_user_id == acc_user.id and row.paid_at is not None
    assert row.paid_log[0]["action"] == "PAID" and row.paid_log[0]["by"] == acc_user.id
    view = _view(ctx.client)
    assert _person(view, "가가")["paid"] is True and view["closing"]["paid"] == 1
    assert view["closing"]["can_reopen"] is False

    resp = ctx.client.post(f"{URL}/closings/{MONTH}/reopen", json={"reason": "틀린 줄"})
    assert resp.status_code == 409 and "돈 드림" in resp.get_json()["error"]

    # 되돌리기는 관리자만 · 까닭 필수
    assert accounting.post(f"{URL}/statements/{row.id}/paid/undo", json={"reason": "잘못 누름"}).status_code == 403
    assert ctx.client.post(f"{URL}/statements/{row.id}/paid/undo", json={"reason": " "}).status_code == 400
    resp = ctx.client.post(f"{URL}/statements/{row.id}/paid/undo", json={"reason": "잘못 누름"})
    assert resp.status_code == 200 and resp.get_json()["data"]["paid"] is False
    row = _statements()["가가"]
    assert row.status == "CLOSED" and row.paid_at is None
    assert [e["action"] for e in row.paid_log] == ["PAID", "UNDO"]
    assert row.paid_log[1]["reason"] == "잘못 누름" and row.paid_log[1]["paid_by"] == acc_user.id
    actions = {a for (a,) in db_session.query(SecurityLog.action).all()}
    assert {"INSTALLER_PAY_PAID", "INSTALLER_PAY_PAID_UNDONE"} <= actions
    assert ctx.client.post(f"{URL}/closings/{MONTH}/reopen", json={"reason": "틀린 줄"}).status_code == 200


def test_paid_only_in_closed_month(ctx):
    _check_all(ctx.client)
    row = _statements()["가가"]   # 확인 끝으로 생긴 OPEN 행
    assert ctx.client.post(f"{URL}/statements/{row.id}/paid").status_code == 409
    assert ctx.client.post(f"{URL}/statements/999999/paid").status_code == 404
