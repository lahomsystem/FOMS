"""설치 시공비 — 지사(협력사) 기사님의 실측비와 월 운영비용(수당-002).

- 실측비: 거점에서 잰 거리로 셈한다. 1km 가 안 되는 거리는 버리고, 정한 거리를 다 채워야 한 번 더한다.
- 거점 주소가 없거나 거리를 못 잰 집은 합계에 넣지 않고 확인 필요에 올린다. 직접 넣은 거리 · 금액은 들어간다.
- 운영비용: 이 달만 · 이 달부터 · 다음 달부터 바꾼다. 시공이 없는 달에도 준다.
- 지사가 아닌 분의 금액 · 사람 사전 · 지문은 그대로다. 마감한 달은 바뀌지 않는다.

저장소가 공개라 단가 · 이름 · 주소는 모두 지어낸 값이다.
"""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from db import db_session
from tests.domains.test_installer_pay_export import _read
from foms.services import datetime_kst
from foms.services.geocode_helpers import compute_address_hash
from foms.services.installer_pay import distance as nightly
from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.adjust import amount_keys
from foms.services.installer_pay.export import build_export
from foms.services.installer_pay.statements import person_fingerprint
from models import InstallerPayDistance, InstallerPayEntry, InstallerPayStatement, Order, OrderScheduleDate, SecurityLog
from tests.domains.test_installer_pay_ticks import DAY, MONTH, URL, _Reading, _client, _order, _settings

BRANCH = "다라지사"
NEXT = "2031-04"
RULE = {"free_km": 80, "base": 20_000, "step_km": 10, "step_pay": 7_000}
HUB = {"address": "가상시 거점로 1", "lat": 37.5, "lng": 127.0}
EMPTY = {"address": "", "lat": None, "lng": None}


def _branch(origin=HUB, start=MONTH, fee=300_000):
    out = {"measure": [{"from": start, "origin": origin, **RULE}], "monthly_fee": []}
    if fee is not None:
        out["monthly_fee"] = [{"from": start, "amount": fee}]
    return out


def _all_settings(branch=None, aliases=()):
    value = _settings()
    value["origin"] = {"address": "가상시 본사로 1", "lat": 37.1, "lng": 127.1}
    worker = {"name": BRANCH, "aliases": list(aliases), "tax_type": "VAT_10"}
    if branch:
        worker["branch"] = branch
    value["workers"].append(worker)
    return value


def _put(client, settings):
    version = client.get(f"{URL}/settings").get_json()["data"]["version"]
    return client.put(f"{URL}/settings", json={"base_version": version, "settings": settings})


def _house(day="2031-03-05", manager=BRANCH, *, name="실측 손님", address="가상시 어느길 7", **kw) -> int:
    days = [day] if isinstance(day, str) else list(day)
    order = Order(received_date="2031-02-01", customer_name=name, phone="010-0000-0000", address=address, product="붙박이장",
                  status=kw.pop("status", "MEASURE"), is_erp_order=True, manager_name=manager,
                  structured_data={"items": [], "schedule": {"measurement": {"date": ",".join(days)}},
                                   "parties": {"manager": kw.pop("party", {"name": manager})}}, **kw)
    db_session.add(order)
    db_session.flush()
    for d in days:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="measurement", date=d, source="beta_schedule"))
    db_session.commit()
    return int(order.id)


@pytest.fixture
def ctx(app, monkeypatch):
    """회계팀 계정 · 지사 한 곳(거점 있음) · 3월 5일 가가 시공 한 건. ``meters`` 는 거점에서 잰 거리."""
    meters: dict[int, int | None] = {}
    today = {"value": date(2031, 4, 2)}
    monkeypatch.setattr(mv, "_default_shipment_settings",
                        lambda: {"construction_workers": ["가가", BRANCH], "as_technicians": []})
    monkeypatch.setattr(mv, "_default_distance_reader",
                        lambda db, orders, origin_key: {o.id: _Reading(meters.get(o.id, 5_000)) for o in orders})
    monkeypatch.setattr(datetime_kst, "get_today_kst", lambda: today["value"])
    client, user = _client(app)
    resp = _put(client, _all_settings(_branch()))
    assert resp.status_code == 200, resp.get_json()
    return SimpleNamespace(app=app, client=client, user=user, meters=meters, today=today, order=_order("시공 손님"))


def _month(client, month=MONTH):
    resp = client.get(f"{URL}/month?month={month}")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _person(client, name=BRANCH, month=MONTH):
    return next((p for p in _month(client, month)["people"] if p["worker"] == name), None)


def _measures(client, month=MONTH):
    return {(m["order_id"], m["day"]): m for m in _person(client, month=month)["branch"]["measures"]}


def _fix(client, order_id, mode, day="2031-03-05", **kw):
    return client.post(f"{URL}/branch/measures", json={"work_date": day, "order_id": order_id, "worker_name": BRANCH,
                                                      "mode": mode, "reason": "길이 달랐음", **kw})


def _fee(client, scope, amount, month=MONTH, **kw):
    return client.post(f"{URL}/branch/monthly", json={"month": month, "worker_name": BRANCH, "scope": scope,
                                                     "amount": amount, "reason": "다시 정함", **kw})


# --------------------------------------------------------------------------- #
# 셈
# --------------------------------------------------------------------------- #
FEES = {0: 20_000, 79: 20_000, 79.9: 20_000, 80: 20_000, 86: 20_000, 89.6: 20_000, 89.9: 20_000, 90: 27_000, 95: 27_000,
        99.9: 27_000, 100: 34_000}


def test_fee_adds_only_when_the_step_is_full(ctx):
    resp = ctx.client.get(f"{URL}/branch/fee-preview", query_string={**RULE, "kms": ",".join(map(str, FEES))})
    assert resp.status_code == 200, resp.get_json()
    assert {r["km"]: r["amount"] for r in resp.get_json()["data"]["rows"]} == FEES
    ids = {_house(name=f"손님 {km}", address=f"가상시 {km}길"): km for km in FEES}
    ctx.meters.update({oid: int(km * 1000) for oid, km in ids.items()})
    rows = _measures(ctx.client)
    assert {ids[oid]: m["amount"] for (oid, _d), m in rows.items()} == FEES
    assert rows[(next(o for o, km in ids.items() if km == 89.6), DAY)]["km"] == 89.6


def test_measure_and_monthly_fee_go_into_construction_before_tax(ctx):
    for i in range(3):
        _house(f"2031-03-{10 + i}", name=f"손님 {i}")
    far = _house("2031-03-20", name="먼 손님")
    ctx.meters[far] = 91_000
    for i in range(4):
        assert ctx.client.post(f"{URL}/manual-lines", json={
            "work_date": "2031-03-07", "worker_name": BRANCH, "order_id": ctx.order, "item_name": f"시공 {i}",
            "units": 1, "work_amount": 100_000 + i, "freight_amount": 10_000}).status_code == 201
    p = _person(ctx.client)
    b = p["branch"]
    assert (b["measure_total"], b["measure_count"], b["monthly_total"]) == (87_000, 4, 300_000)
    assert (b["install_total"], p["construction"]) == (400_006, 787_006)
    assert (p["freight"], p["total"], p["tax"]["vat"], p["pay"]) == (40_000, 827_006, 82_700, 909_706)
    assert b["after_tax"] == {"construction": 865_706, "extras": 0, "freight": 44_000, "adjustment": 0}
    assert sum(b["after_tax"].values()) == p["pay"]   # 나눠 적은 세후 금액을 더하면 실지급액과 1원도 다르지 않다
    assert b["notes"] == []
    amounts, unsure, _names = amount_keys(p)
    assert sum(amounts.values()) == p["total"] and not unsure
    assert _month(ctx.client)["summary"]["branch"] == {"measure_total": 87_000, "measure_count": 4, "monthly_total": 300_000}


def test_other_workers_and_months_before_start_are_untouched(ctx):
    _house()
    with_branch = _person(ctx.client, "가가")
    assert "branch" not in with_branch
    assert _put(ctx.client, _all_settings()).status_code == 200
    plain = _month(ctx.client)
    assert next(p for p in plain["people"] if p["worker"] == "가가") == with_branch
    assert "branch" not in plain["summary"] and [p["worker"] for p in plain["people"]] == ["가가"]
    assert _put(ctx.client, _all_settings(_branch(start=NEXT))).status_code == 200
    assert _month(ctx.client)["people"] == plain["people"]   # 시작하는 달보다 앞 달은 그대로
    saved = ctx.client.get(f"{URL}/settings").get_json()["data"]["settings"]["workers"]
    assert "branch" not in saved[0] and saved[1]["branch"]["measure"][0]["from"] == NEXT


# --------------------------------------------------------------------------- #
# 어느 집을 세나
# --------------------------------------------------------------------------- #
def test_which_houses_count(ctx):
    twice = _house(["2031-03-05", "2031-03-12"], name="두 번 잰 손님")
    cancelled = _house(status="CANCELLED", name="취소 손님", address="가상시 취소길 1")
    after_delete = _house("2031-03-20", deleted_at="2031-03-10 10:00:00", status="DELETED", name="먼저 지운 손님")
    visited_then_deleted = _house("2031-03-08", deleted_at="2031-03-10 10:00:00", status="DELETED", name="다녀온 뒤 지움")
    first_of_two = _house("2031-03-09", party={"name": BRANCH, "names": [BRANCH, "본사 직원"]}, name="대표 손님")
    second = _house("2031-03-09", manager="본사 직원", party={"name": "본사 직원", "names": ["본사 직원", BRANCH]})
    own = _house(is_self_measurement=True)
    office = _house(manager="본사 직원")
    spaced = _house("2031-03-11", manager="다라 지사", name="띄어 쓴 담당자")
    rows = _measures(ctx.client)
    assert set(rows) == {(twice, "2031-03-05"), (twice, "2031-03-12"), (cancelled, "2031-03-05"),
                         (visited_then_deleted, "2031-03-08"), (first_of_two, "2031-03-09"), (spaced, "2031-03-11")}
    assert rows[(cancelled, "2031-03-05")]["cancelled"] and rows[(cancelled, "2031-03-05")]["amount"] == 20_000
    assert {o for (o, _d), m in rows.items() if m.get("same_order")} == {twice}
    assert not {after_delete, second, own, office} & {o for o, _d in rows}


def test_not_visited_yet_stays_out_and_same_house_is_marked(ctx):
    ctx.today["value"] = date(2031, 3, 6)
    done, later = _house(), _house("2031-03-07", name="내일 손님")
    pair = _house(name="같은 집 다른 주문")
    p = _person(ctx.client)
    rows = {m["order_id"]: m for m in p["branch"]["measures"]}
    assert (rows[done]["status"], rows[later]["status"], rows[later]["amount"]) == ("ok", "before", None)
    assert p["branch"]["measure_total"] == 40_000 and p["checks"] == []
    assert rows[done]["same_house"] and rows[pair]["same_house"] and "same_house" not in rows[later]


# --------------------------------------------------------------------------- #
# 거점 주소 없음 · 거리 못 잼
# --------------------------------------------------------------------------- #
def test_empty_hub_gives_no_fee_and_says_so(ctx):
    assert _put(ctx.client, _all_settings(_branch(origin=EMPTY))).status_code == 200
    a, b = _house(), _house("2031-03-06", name="다른 손님")
    view = _month(ctx.client)
    p = next(p for p in view["people"] if p["worker"] == BRANCH)
    assert p["branch"]["origin_state"] == "empty" and p["branch"]["measure_total"] == 0
    assert [m["status"] for m in p["branch"]["measures"]] == ["no_origin", "no_origin"]
    assert p["construction"] == 300_000 and p["checks"] == ["거점 주소 없음"] and p["can_check"] is False
    issues = ctx.client.get(f"{URL}/issues?month={MONTH}").get_json()["data"]
    kind = next(k for k in issues["kinds"] if k["code"] == "NO_BRANCH_ORIGIN")
    assert kind["count"] == 1 and kind["items"][0]["worker"] == BRANCH   # 집이 여럿이어도 한 건
    assert _fix(ctx.client, a, "amt", amount=33_000).status_code == 201
    assert _fix(ctx.client, b, "km", day="2031-03-06", km="96.2").status_code == 201
    p = _person(ctx.client)
    assert (p["branch"]["measure_total"], p["checks"], p["can_check"]) == (60_000, [], True)


def test_unmeasured_distance_is_held_until_typed(ctx):
    oid = _house()
    ctx.meters[oid] = None
    p = _person(ctx.client)
    assert p["checks"] == ["실측 거리 못 잼"] and p["branch"]["measures"][0]["status"] == "no_distance"
    assert amount_keys(p)[1] == {("measure", DAY, oid, None)}
    first = _fix(ctx.client, oid, "km", km="90").get_json()["data"]["entry"]
    row, = _person(ctx.client)["branch"]["measures"]
    assert (row["amount"], row["km"], row["mode"], row["entry_id"]) == (27_000, 90.0, "km", first["id"])
    assert row["record"]["reason"] == "길이 달랐음" and row["record"]["created_by"] == ctx.user.name
    assert _fix(ctx.client, oid, "off").status_code == 409   # 화면이 앞 기록을 모르면 막는다
    assert _fix(ctx.client, oid, "off", replaces=first["id"]).status_code == 201
    row, = _person(ctx.client)["branch"]["measures"]
    assert (row["amount"], row["mode"]) == (0, "off")
    assert ctx.client.post(f"{URL}/branch/entries/{row['entry_id']}/void", json={}).status_code == 200
    assert _person(ctx.client)["branch"]["measures"][0]["status"] == "no_distance"
    actions = {x.action for x in db_session.query(SecurityLog).filter(SecurityLog.target_id == row["entry_id"])}
    assert {"INSTALLER_PAY_MEASURE_SAVED", "INSTALLER_PAY_BRANCH_VOIDED"} <= actions


class _Converter:
    """카카오 대신 쓰는 변환기. 어디에서 잰 것인지만 적어 둔다."""

    def __init__(self):
        self.starts: list[tuple] = []

    def calculate_route(self, start_lat, start_lng, *_a, **_kw):
        self.starts.append((start_lat, start_lng))
        return {"status": "success", "distance_m": 90_500, "distance_km": 90.5}


@pytest.mark.parametrize("head_office", [True, False])
def test_night_measures_from_the_hub(ctx, head_office):
    value = _all_settings(_branch())
    if not head_office:
        value["origin"] = EMPTY
    this_month, last_month = _house("2031-04-03"), _house("2031-03-05", name="지난달 손님", address="가상시 다른길 8")
    office, old = _house("2031-04-03", manager="본사 직원", address="가상시 본사길 9"), _house("2031-01-05", address="가상시 옛길 1")
    for i, oid in enumerate((this_month, last_month, office, old)):
        order = db_session.get(Order, oid)
        order.lat, order.lng, order.geocode_status = 36.0 + i / 10, 127.0, "success"
        order.address_hash = compute_address_hash(order.address)
    db_session.commit()
    converter = _Converter()
    # 밤 작업에는 새 코드 스위치가 없어 늘 옛 셈이 돈다
    summary = nightly.run_nightly(db_session, settings=value, converter=converter, today=date(2031, 4, 2))
    assert summary["ok"] == 2 and converter.starts == [(HUB["lat"], HUB["lng"])] * 2
    hub_key = nightly.origin_key_for(HUB["lat"], HUB["lng"])
    hashes = {db_session.get(Order, oid).address_hash for oid in (this_month, last_month)}
    assert {(r.origin_key, r.address_hash) for r in db_session.query(InstallerPayDistance)} == {(hub_key, h) for h in hashes}


def test_add_a_house_that_is_not_listed(ctx):
    other = _house(manager="본사 직원", name="본사 담당 손님")
    assert (other, DAY) not in _measures(ctx.client)
    made = _fix(ctx.client, other, "amt", amount=20_000, added=True).get_json()["data"]["entry"]
    row = _measures(ctx.client)[(other, DAY)]
    assert (row["added"], row["status"], row["amount"], row["customer_name"]) == (True, "ok", 20_000, "본사 담당 손님")
    assert ctx.client.post(f"{URL}/branch/entries/{made['id']}/void", json={}).status_code == 200
    assert (other, DAY) not in _measures(ctx.client)


def test_fixed_row_is_not_paid_after_the_date_moves(ctx):
    oid = _house()
    assert _fix(ctx.client, oid, "amt", amount=50_000).status_code == 201
    order = db_session.get(Order, oid)
    order.structured_data = {**order.structured_data, "schedule": {"measurement": {"date": "2031-03-09"}}}
    db_session.query(OrderScheduleDate).filter_by(order_id=oid).update({"date": "2031-03-09"})
    db_session.commit()
    rows = _measures(ctx.client)
    assert (rows[(oid, DAY)]["status"], rows[(oid, DAY)]["amount"]) == ("moved", None)
    assert rows[(oid, "2031-03-09")]["amount"] == 20_000
    p = _person(ctx.client)
    assert p["branch"]["measure_total"] == 20_000
    assert p["checks"] == ["고친 뒤 실측일 바뀜"] and p["can_check"] is False   # 모르고 두 번 드리지 않게 먼저 확인한다
    issues = ctx.client.get(f"{URL}/issues?month={MONTH}").get_json()["data"]
    assert next(k for k in issues["kinds"] if k["code"] == "BRANCH_MOVED")["items"][0]["order_id"] == oid
    assert ctx.client.post(f"{URL}/branch/entries/{rows[(oid, DAY)]['entry_id']}/void", json={}).status_code == 200
    p = _person(ctx.client)
    assert [m["day"] for m in p["branch"]["measures"]] == ["2031-03-09"] and p["checks"] == [] and p["can_check"]


# --------------------------------------------------------------------------- #
# 운영비용
# --------------------------------------------------------------------------- #
def _monthly(client, month):
    return (_person(client, month=month)["branch"]["monthly"] or {}).get("amount")


def test_monthly_fee_scopes(ctx):
    assert _monthly(ctx.client, MONTH) == _monthly(ctx.client, NEXT) == 300_000   # 일이 하나도 없는 달에도
    once = _fee(ctx.client, "this", 250_000)
    assert once.status_code == 201, once.get_json()
    assert (_monthly(ctx.client, MONTH), _monthly(ctx.client, NEXT)) == (250_000, 300_000)
    assert _fee(ctx.client, "from_next", 400_000).status_code == 201
    assert (_monthly(ctx.client, MONTH), _monthly(ctx.client, NEXT)) == (250_000, 400_000)
    assert _fee(ctx.client, "from_this", 350_000).status_code == 201   # 이 달만 고친 것은 꺼진다
    assert (_monthly(ctx.client, MONTH), _monthly(ctx.client, NEXT)) == (350_000, 400_000)
    rows = ctx.client.get(f"{URL}/settings").get_json()["data"]["settings"]["workers"][1]["branch"]["monthly_fee"]
    assert [(r["from"], r["amount"]) for r in rows] == [(MONTH, 350_000), (NEXT, 400_000)]
    again = _fee(ctx.client, "this", 0).get_json()["data"]["entry"]
    assert _monthly(ctx.client, MONTH) == 0
    assert ctx.client.post(f"{URL}/branch/entries/{again['id']}/void", json={}).status_code == 200
    assert _monthly(ctx.client, MONTH) == 350_000


def test_money_already_typed_elsewhere_is_pointed_out(ctx):
    assert ctx.client.post(f"{URL}/manual-lines", json={
        "work_date": DAY, "worker_name": BRANCH, "order_id": ctx.order, "item_name": "3월 실측비", "units": 0,
        "work_amount": 20_000, "freight_amount": 0}).status_code == 201
    note, = _person(ctx.client)["branch"]["notes"]
    assert "3월 실측비" in note


# --------------------------------------------------------------------------- #
# 마감 · 조정 · 지문
# --------------------------------------------------------------------------- #
def _close(ctx, month=MONTH):
    for p in _month(ctx.client, month)["people"]:
        resp = ctx.client.put(f"{URL}/checks", json={"month": month, "worker_key": p["worker_key"], "checked": True,
                                                     "fingerprint": p["fingerprint"]})
        assert resp.status_code == 200, resp.get_json()
    resp = ctx.client.post(f"{URL}/closings", json={"month": month})
    assert resp.status_code in (200, 201), resp.get_json()


def test_closed_month_does_not_move(ctx):
    oid = _house()
    _close(ctx)
    before = _person(ctx.client)
    assert before["branch"]["measure_total"] == 20_000 and "basis" not in before
    assert _fix(ctx.client, oid, "amt", amount=1).status_code == 409
    assert _fee(ctx.client, "this", 1).status_code == 409 and _fee(ctx.client, "from_this", 1).status_code == 409
    changed = _branch(fee=999_999)
    changed["measure"][0].update(base=1, origin=EMPTY)
    assert _put(ctx.client, _all_settings(changed)).status_code == 200
    assert _person(ctx.client) == {**before, "settings_version": before["settings_version"]}
    april = _month(ctx.client, NEXT)
    assert all(not p["adjustments"] for p in april["people"])   # 설정만 바뀐 것은 지난달 조정이 되지 않는다
    assert april["closing"]["notices"] == []


def test_house_added_after_payment_becomes_an_adjustment(ctx):
    _house()
    _close(ctx)
    db_session.query(InstallerPayStatement).update({"status": "PAID"})
    db_session.commit()
    late = _house("2031-03-21", name="늦게 적은 손님")
    p = _person(ctx.client, month=NEXT)
    line, = p["adjustments"]
    assert (line["kind"], line["order_id"], line["amount"]) == ("measure", late, 20_000)


def test_fingerprint_follows_branch_money(ctx):
    oid = _house()
    first = _person(ctx.client)
    assert first["fingerprint"] == person_fingerprint(first)
    assert _fix(ctx.client, oid, "off").status_code == 201
    second = _person(ctx.client)
    assert _fee(ctx.client, "this", 310_000).status_code == 201
    assert len({first["fingerprint"], second["fingerprint"], _person(ctx.client)["fingerprint"]}) == 3


# --------------------------------------------------------------------------- #
# 조회 수 · 엑셀 · 권한 · 틀린 값
# --------------------------------------------------------------------------- #
def _queries(ctx):
    seen: list[str] = []
    engine = db_session.get_bind()

    def count(_conn, _cur, statement, *_a):
        seen.append(statement)
    event.listen(engine, "before_cursor_execute", count)
    try:
        db_session.expire_all()
        _month(ctx.client)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    return len(seen)


def test_query_count_does_not_grow_with_houses(ctx):
    _house()
    few = _queries(ctx)
    for i in range(40):
        _house(f"2031-03-{i % 28 + 1:02d}", name=f"손님 {i}")
    assert _queries(ctx) == few
    assert _put(ctx.client, _all_settings()).status_code == 200
    assert few - _queries(ctx) == 2   # 지사가 있을 때만 주문과 실측일 조회가 하나씩 는다(거리는 시험에서 가짜)


def test_excel_rows_add_up(ctx):
    _house()
    held = _house("2031-03-06", name="못 잰 손님")
    ctx.meters[held] = None
    assert ctx.client.get(f"{URL}/export?month={MONTH}").status_code == 200
    p = _person(ctx.client)
    rows = _read(build_export(_month(ctx.client)))[BRANCH]
    sums = [(r[0], r[6]) for r in rows if len(r) > 6]
    assert [won for name, won in sums if name == "실측비"] == [20_000, None]
    assert dict(sums)["운영비용"] == 300_000 and dict(sums)["시공비 합"] == p["construction"] == 320_000


@pytest.mark.parametrize("role, team", [("VIEWER", None), ("MANAGER", "CS"), ("STAFF", "CONSTRUCTION")])
def test_only_accounting_can_change(ctx, role, team):
    oid = _house()
    client, _user = _client(ctx.app, role, team)
    for path, body in (("measures", {}), ("monthly", {}), ("entries/1/void", {}), ("distances", {})):
        assert client.post(f"{URL}/branch/{path}", json=body).status_code == 403
    assert client.get(f"{URL}/branch/fee-preview").status_code == 403
    assert db_session.query(InstallerPayEntry).filter_by(order_id=oid).count() == 0


def test_wrong_values_are_refused(ctx):
    oid = _house()
    for mode, bad in (("km", {"km": ""}), ("km", {"km": -1}), ("km", {"km": 5_000}), ("amt", {"amount": -1}),
                      ("amt", {"amount": ""}), ("뭐", {}), ("off", {"reason": " "}), ("off", {"worker_name": "가가"})):
        assert _fix(ctx.client, oid, mode, **bad).status_code == 400, (mode, bad)
    assert _fix(ctx.client, 99_999_999, "off").status_code == 404
    for bad in ({"month": "2031-13"}, {"scope": "언제"}, {"amount": "가"}, {"reason": ""}):
        assert _fee(ctx.client, bad.pop("scope", "this"), bad.pop("amount", 1), **bad).status_code == 400
    for wrong in ({"step_km": 0}, {"base": ""}, {"from": "2031-3"}):
        branch = _branch()
        branch["measure"][0].update(wrong)
        assert _put(ctx.client, _all_settings(branch)).status_code == 400, wrong
    twice = _branch()
    twice["monthly_fee"] *= 2
    assert _put(ctx.client, _all_settings(twice)).status_code == 400
