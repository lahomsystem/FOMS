"""설치 시공비 — 기사님 세부 창 품목 줄 회계 체크(``TICK``, 사장님 12-22).

- 체크하면 줄에 누른 사람 · 때 · 색 번호가 붙는다. 회계팀 두 사람은 색이 다르고, 회계팀이 아닌 관리자는 따로 정한 색이다.
- 다른 회계팀 사람이 풀 수 있고, 행은 남아 누가 체크했고 누가 풀었는지 보인다. 같은 사람이 두 번 체크하면 409.
- 두 사람이 체크하면 확인 완료다. 그 줄에 걸린 고치기는 모두 409 이고, 체크를 풀거나 주문이 바뀌면 다시 고칠 수 있다(12-28).
- 체크한 뒤 그 줄이 고쳐지면(품목 고침 · 추가 금액 · 단가 바뀜) 체크가 풀리고 '체크 뒤 고침'이 뜬다. 다시 체크하면 사라진다.
- 마감한 달은 넣기 · 풀기 모두 409. 회계 · 관리자가 아니면 403.
- 체크는 금액 · 합계 · 확인 끝 지문에 닿지 않는다.

저장소가 공개라 단가 · 이름은 모두 지어낸 값이다. 출고 설정 · 거리 읽기 · 오늘 날짜는 가짜로 바꿔 끼운다.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services import datetime_kst
from tests.support.crew_pay_paths import ADMIN_COLOR, PALETTE_SIZE, color_numbers, month_view as mv, person_fingerprint
from tests.support.graft_char import fresh_tick
from models import InstallerPayEntry, Order, SecurityLog
from tests.domains.test_auth_finance import _login, _make_user

ROOT = Path(__file__).resolve().parents[2]
URL = "/api/installer-pay"
MONTH = "2031-03"
DAY = "2031-03-05"
TODAY = date(2031, 4, 2)
DENIED = [("VIEWER", None), ("MANAGER", "CS"), ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION")]


def _settings(rate=1_000):
    return {"price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": rate}}],
            "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
            "workers": [{"name": "가가", "aliases": [], "tax_type": "NONE"}]}


class _Reading:
    def __init__(self, meters):
        self.meters, self.source, self.reason, self.previous_m = meters, "MEMORY", "", None


@pytest.fixture
def fakes(monkeypatch):
    monkeypatch.setattr(mv, "_default_shipment_settings",
                        lambda: {"construction_workers": ["가가"], "as_technicians": []})
    monkeypatch.setattr(mv, "_default_distance_reader",
                        lambda db, orders, origin_key: {o.id: _Reading(5_000) for o in orders})
    monkeypatch.setattr(datetime_kst, "get_today_kst", lambda: TODAY)


def _client(app, role="STAFF", team="ACCOUNTING"):
    user = _make_user(role, team)
    client = app.test_client()
    _login(client, user)
    return client, SimpleNamespace(id=int(user.id), name=str(user.name))


def _order(name, width="3000") -> int:
    order = Order(received_date="2031-02-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 1",
                  product="붙박이장", status="COMPLETED", is_erp_order=True,
                  structured_data={"items": [{"product_name": "붙박이장", "spec_width": width}],
                                   "schedule": {"construction": {"date": DAY}},
                                   "shipment": {"construction_workers": ["가가"]}})
    db_session.add(order)
    db_session.commit()
    return int(order.id)


@pytest.fixture
def ctx(app, fakes):
    """회계팀 계정 · 설정 · 3월 5일 가가 주문 둘."""
    client, user = _client(app)
    resp = client.put(f"{URL}/settings", json={"base_version": 0, "settings": _settings()})
    assert resp.status_code == 200, resp.get_json()
    orders = [_order("체크 손님 하나"), _order("체크 손님 둘", width="1500")]
    return SimpleNamespace(app=app, client=client, user=user, orders=orders)


def _view(client):
    resp = client.get(f"{URL}/month?month={MONTH}")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _lines(client):
    gaga = next(p for p in _view(client)["people"] if p["worker"] == "가가")
    return gaga["days"][0]["lines"]


def _tick(client, line, **kw):
    body = {"work_date": DAY, "worker_name": "가가", "order_id": line["order_id"], "item_ref": line["item_ref"],
            "snapshot": {"item_name": line["item_name"], "units": line["units"], "amount": line["amount"]}}
    body.update(kw)
    answer = client.post(f"{URL}/ticks", json=body)
    fresh_tick()   # 체크 뒤에 하는 고침이 체크와 같은 시각으로 적히지 않게
    return answer


def _untick(client, tick_id):
    return client.post(f"{URL}/ticks/{tick_id}/void", json={})


def _row(tick_id):
    db_session.expire_all()
    return db_session.get(InstallerPayEntry, tick_id)


# --------------------------------------------------------------------------- #
# 넣기 · 풀기 · 겹침 · 권한
# --------------------------------------------------------------------------- #
def test_tick_shows_who_when_and_color_then_another_accountant_unticks(ctx):
    line = _lines(ctx.client)[0]
    assert line["tick"] is None and line["tick_stale"] is None
    resp = _tick(ctx.client, line)
    assert resp.status_code == 201, resp.get_json()
    tick_id = resp.get_json()["data"]["tick"]["id"]

    shown = _lines(ctx.client)[0]["tick"]
    assert shown["id"] == tick_id and shown["by"] == ctx.user.name
    assert len(shown["at"]) == 16 and 0 <= shown["color"] < PALETTE_SIZE   # 회계팀 → 8색 가운데 하나
    row = _row(tick_id)
    assert (row.kind, int(row.amount), row.worker_key) == ("TICK", 0, "가가")

    other, other_user = _client(ctx.app)
    off = _untick(other, tick_id)
    assert off.status_code == 200, off.get_json()
    row = _row(tick_id)
    assert row.voided_at is not None and row.voided_by_user_id == other_user.id
    assert row.created_by_user_id == ctx.user.id   # 행은 남아 누가 체크했는지 그대로
    assert _lines(ctx.client)[0]["tick"] is None
    assert _untick(other, tick_id).status_code == 409   # 이미 풀린 체크
    actions = {log.action for log in db_session.query(SecurityLog).filter(SecurityLog.target_id == tick_id)}
    assert {"INSTALLER_PAY_TICK_CREATED", "INSTALLER_PAY_TICK_VOIDED"} <= actions


def test_same_line_twice_is_409_and_other_line_is_free(ctx):
    first, second = _lines(ctx.client)[:2]
    assert _tick(ctx.client, first).status_code == 201
    dup = _tick(ctx.client, first)
    assert dup.status_code == 409 and dup.get_json()["success"] is False
    assert _tick(ctx.client, second).status_code == 201


@pytest.mark.parametrize("role, team", DENIED)
def test_others_cannot_tick_or_untick(ctx, role, team):
    line = _lines(ctx.client)[0]
    tick_id = _tick(ctx.client, line).get_json()["data"]["tick"]["id"]
    client, _ = _client(ctx.app, role, team)
    assert _tick(client, line).status_code == 403
    assert _untick(client, tick_id).status_code == 403


def test_bad_payload_is_400_and_unknown_tick_is_404(ctx):
    line = _lines(ctx.client)[0]
    assert _tick(ctx.client, line, order_id="abc").status_code == 400
    assert _tick(ctx.client, line, item_ref="").status_code == 400
    assert _untick(ctx.client, 999_999).status_code == 404


# --------------------------------------------------------------------------- #
# 두 사람이 체크하면 확인 완료 · 잠금
# --------------------------------------------------------------------------- #
def _entry(line, **kw):
    return {"work_date": DAY, "worker_name": "가가", "order_id": line["order_id"], "item_ref": line["item_ref"], "reason": "현장 협의",
            "snapshot": {"item_name": line["item_name"], "item_units": str(line["item_units"])}, **kw}


def _changes(line):
    """그날 첫 줄에 걸리는 고치기 전부."""
    day = {"work_date": DAY, "worker_name": "가가", "reason": "현장 협의", "kind": "OVERRIDE", "override_mode": "AMOUNT", "amount": 5}
    return {"시공비": _entry(line, kind="OVERRIDE", override_target="ITEM", override_mode="AMOUNT", amount=7_777),
            "시공자": _entry(line, kind="WORKER", workers=["가가"]), "시공자 지우기": _entry(line, kind="WORKER", cleared=True),
            "분류": _entry(line, kind="CATEGORY", category="붙박이장"), "추가": _entry(line, kind="EXTRA", amount=500),
            "하루 추가": {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "amount": 500},
            "운임": {**day, "override_target": "FREIGHT"}, "채움": {**day, "override_target": "FILL"}}


def _two_ticks(ctx, line):
    other, other_user = _client(ctx.app)
    first = _tick(ctx.client, line)
    second = _tick(other, line)
    assert (first.status_code, second.status_code) == (201, 201), second.get_json()
    return first.get_json()["data"]["tick"]["id"], other, other_user


def test_second_person_completes_the_line(ctx):
    line = _lines(ctx.client)[0]
    _tick(ctx.client, line)
    half = _lines(ctx.client)[0]["tick"]
    assert (half["done"], half["second"], half["mine"]) == (False, None, True)
    assert _tick(ctx.client, line).status_code == 409   # 같은 사람은 두 번째가 될 수 없다

    other, other_user = _client(ctx.app)
    assert _lines(other)[0]["tick"]["mine"] is False
    saved = _tick(other, line).get_json()["data"]["tick"]
    assert (saved["id"], saved["second_by_user_id"]) == (half["id"], other_user.id)
    done = _lines(other)[0]["tick"]
    assert done["done"] is True and done["by"] == ctx.user.name and done["mine"] is False
    assert done["second"]["by"] == other_user.name and done["second"]["mine"] is True and len(done["second"]["at"]) == 16
    assert done["second"]["color"] != done["color"]
    third, _ = _client(ctx.app)
    assert _tick(third, line).status_code == 409


@pytest.mark.parametrize("name", ["시공비", "시공자", "시공자 지우기", "분류", "추가", "하루 추가", "운임", "채움"])
def test_completed_line_refuses_every_change_until_released(ctx, name):
    line = _lines(ctx.client)[0]
    tick_id, other, _ = _two_ticks(ctx, line)
    body = _changes(line)[name]
    denied = ctx.client.post(f"{URL}/entries", json=body)
    assert denied.status_code == 409 and "확인 완료한 줄" in denied.get_json()["error"], denied.get_json()
    assert _lines(ctx.client)[0]["tick"]["done"] is True

    assert _untick(other, tick_id).status_code == 200
    assert _lines(ctx.client)[0]["tick"] is None   # 두 체크가 함께 풀린다
    allowed = ctx.client.post(f"{URL}/entries", json=body)
    assert allowed.status_code == 201, allowed.get_json()


def test_other_lines_and_half_ticked_line_stay_open(ctx):
    first, second = _lines(ctx.client)[:2]
    _two_ticks(ctx, first)
    assert _tick(ctx.client, second).status_code == 201
    assert ctx.client.post(f"{URL}/entries", json=_changes(second)["시공비"]).status_code == 201
    assert ctx.client.post(f"{URL}/entries", json=_changes(second)["추가"]).status_code == 201
    assert _lines(ctx.client)[0]["tick"]["done"] is True


def test_completed_line_keeps_its_entries(ctx):
    line = _lines(ctx.client)[0]
    entry = ctx.client.post(f"{URL}/entries", json=_changes(line)["추가"]).get_json()["data"]["entry"]["id"]
    _two_ticks(ctx, line)
    denied = ctx.client.post(f"{URL}/entries/{entry}/void", json={"reason": "잘못 넣음"})
    assert denied.status_code == 409 and _row(entry).voided_at is None


def test_order_change_opens_a_completed_line(ctx):
    line = _lines(ctx.client)[0]
    _two_ticks(ctx, line)
    ctx.client.put(f"{URL}/settings", json={"base_version": 1, "settings": _settings(rate=2_000)})
    now = _lines(ctx.client)[0]
    assert now["tick"] is None and now["tick_stale"]["what"] == "내용 바뀜"
    assert ctx.client.post(f"{URL}/entries", json=_changes(now)["시공비"]).status_code == 201


def test_second_tick_on_changed_line_is_refused(ctx):
    line = _lines(ctx.client)[0]
    _tick(ctx.client, line)
    other, _ = _client(ctx.app)
    seen = {**line, "amount": line["amount"] + 1}
    assert _tick(other, seen).status_code == 409


# --------------------------------------------------------------------------- #
# 체크 뒤 고침
# --------------------------------------------------------------------------- #
def test_item_override_after_tick_clears_it_and_retick_replaces(ctx):
    line = _lines(ctx.client)[0]
    old_id = _tick(ctx.client, line).get_json()["data"]["tick"]["id"]
    editor, editor_user = _client(ctx.app)
    fix = editor.post(f"{URL}/entries", json={
        "kind": "OVERRIDE", "override_target": "ITEM", "override_mode": "AMOUNT", "work_date": DAY, "worker_name": "가가",
        "order_id": line["order_id"], "item_ref": line["item_ref"], "amount": 7_777, "reason": "현장 협의",
        "snapshot": {"item_name": line["item_name"], "item_units": str(line["item_units"])}})
    assert fix.status_code == 201, fix.get_json()

    now = next(ln for ln in _lines(ctx.client) if ln["order_id"] == line["order_id"])
    assert now["tick"] is None
    stale = now["tick_stale"]
    assert (stale["id"], stale["by"], stale["what"]) == (old_id, editor_user.name, "시공비 고침")
    assert len(stale["at"]) == 16

    again = _tick(ctx.client, now, replaces=old_id)
    assert again.status_code == 201, again.get_json()
    assert again.get_json()["data"]["voided"]["id"] == old_id
    fresh = next(ln for ln in _lines(ctx.client) if ln["order_id"] == line["order_id"])
    assert fresh["tick_stale"] is None and fresh["tick"]["id"] == again.get_json()["data"]["tick"]["id"]
    assert _row(old_id).voided_by_user_id == ctx.user.id


def test_replaces_must_point_at_same_line(ctx):
    first, second = _lines(ctx.client)[:2]
    first_id = _tick(ctx.client, first).get_json()["data"]["tick"]["id"]
    assert _tick(ctx.client, second, replaces=first_id).status_code == 409
    assert _row(first_id).voided_at is None


def test_day_extra_after_tick_marks_only_the_line_it_lands_on(ctx):
    lines = _lines(ctx.client)
    for ln in lines:
        assert _tick(ctx.client, ln).status_code == 201
    extra = ctx.client.post(f"{URL}/entries", json={"kind": "EXTRA", "work_date": DAY, "worker_name": "가가",
                                                    "amount": 500, "extra_key": "기타", "reason": "계단"})
    assert extra.status_code == 201, extra.get_json()
    after = _lines(ctx.client)
    assert after[0]["tick"] is None and after[0]["tick_stale"]["what"] == "추가 금액"   # 하루 추가는 그날 첫 줄에 붙는다
    assert after[1]["tick"] is not None and after[1]["tick_stale"] is None


def test_rate_change_after_tick_is_caught_by_snapshot(ctx):
    line = _lines(ctx.client)[0]
    assert _tick(ctx.client, line).status_code == 201
    resp = ctx.client.put(f"{URL}/settings", json={"base_version": 1, "settings": _settings(rate=2_000)})
    assert resp.status_code == 200, resp.get_json()
    now = next(ln for ln in _lines(ctx.client) if ln["order_id"] == line["order_id"])
    assert now["tick"] is None and now["tick_stale"]["what"] == "내용 바뀜" and now["tick_stale"]["by"] == ""


# --------------------------------------------------------------------------- #
# 색
# --------------------------------------------------------------------------- #
def test_two_accountants_get_different_colors_and_admin_gets_own(ctx):
    first, second = _lines(ctx.client)[:2]
    other, _ = _client(ctx.app)
    assert _tick(ctx.client, first).status_code == 201
    assert _tick(other, second).status_code == 201
    lines = _lines(ctx.client)
    assert lines[0]["tick"]["color"] != lines[1]["tick"]["color"]

    admin, _ = _client(ctx.app, "ADMIN", None)
    assert _untick(admin, lines[1]["tick"]["id"]).status_code == 200
    assert _tick(admin, second).status_code == 201
    assert _lines(ctx.client)[1]["tick"]["color"] == ADMIN_COLOR


def test_color_numbers_wrap_and_skip_non_accounting():
    users = [SimpleNamespace(id=i, role="STAFF", team="ACCOUNTING", is_active=True, partner_org_id=None)
             for i in range(10, 20)]
    users.append(SimpleNamespace(id=5, role="ADMIN", team=None, is_active=True, partner_org_id=None))
    colors = color_numbers(users)
    assert [colors[i] for i in range(10, 20)] == [0, 1, 2, 3, 4, 5, 6, 7, 0, 1]
    assert colors[5] == ADMIN_COLOR


# --------------------------------------------------------------------------- #
# 돈 · 지문 · 마감
# --------------------------------------------------------------------------- #
def _without_ticks(person):
    out = dict(person)
    out["days"] = [{**d, "lines": [{k: v for k, v in ln.items() if k not in ("tick", "tick_stale")}
                                   for ln in d.get("lines") or []]} for d in person["days"]]
    return out


def test_tick_never_touches_money_or_fingerprint(ctx):
    before = next(p for p in _view(ctx.client)["people"] if p["worker"] == "가가")
    for ln in before["days"][0]["lines"]:
        assert _tick(ctx.client, ln).status_code == 201
    after = next(p for p in _view(ctx.client)["people"] if p["worker"] == "가가")
    assert all(ln["tick"] for ln in after["days"][0]["lines"])
    assert after["fingerprint"] == before["fingerprint"]
    assert person_fingerprint(_without_ticks(after)) == person_fingerprint(_without_ticks(before))
    for key in ("construction", "extras", "freight", "total", "pay"):
        assert after[key] == before[key], key
    assert _without_ticks(after) == _without_ticks(before)


def test_closed_month_refuses_tick_and_untick(ctx):
    line, other = _lines(ctx.client)[:2]
    tick_id = _tick(ctx.client, line).get_json()["data"]["tick"]["id"]
    admin, _ = _client(ctx.app, "ADMIN", None)
    for p in _view(admin)["people"]:
        resp = admin.put(f"{URL}/checks", json={"month": MONTH, "worker_key": p["worker_key"], "checked": True,
                                                "fingerprint": p["fingerprint"]})
        assert resp.status_code == 200, resp.get_json()
    closed = admin.post(f"{URL}/closings", json={"month": MONTH})
    assert closed.status_code == 201, closed.get_json()
    assert _tick(ctx.client, other).status_code == 409
    assert _untick(ctx.client, tick_id).status_code == 409
    assert _row(tick_id).voided_at is None


# --------------------------------------------------------------------------- #
# 마이그레이션
# --------------------------------------------------------------------------- #
def test_migration_chain_and_shape() -> None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    assert script.get_revision("instpay_03").down_revision == "menuchoice_01"
    assert len(script.get_heads()) == 1
    text = (ROOT / "migrations" / "versions" / "instpay_03_line_tick.py").read_text(encoding="utf-8")
    assert "uq_installer_pay_entries_tick" in text and "ck_installer_pay_entries_tick_ref" in text
    assert "def downgrade" in text and "kind = 'TICK'" in text
