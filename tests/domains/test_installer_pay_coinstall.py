"""설치 시공비 — 같이 시공한 품목 줄 고치기(2026-12-15 사장님 결정, :mod:`foms.services.installer_pay.co_install`).

- 첫 고침(``together: FIRST``)은 같이 시공한 분 모두의 이름으로 같은 고침을 넣는다.
- 누가 고친 뒤 ``FIRST`` 가 오면 409(고르게). ``ALL`` 은 모두의 앞 고침을 무효로 돌리고 새로, ``ONE`` 은 이 사람만.
- 혼자 한 줄 · ``together`` 없는 옛 요청은 한 건만. 마감된 달은 409 이고 아무것도 안 들어간다.
- 달 화면 품목 줄에 같이 시공한 분(``co_workers``)이 실린다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.installer_pay import day_closing, month_view as mv
from foms.services.installer_pay.phone_view_lines import _day_lines
from models import InstallerPayEntry, InstallerPayStatement, Order
from tests.domains.test_auth_finance import _login, _make_user

URL = "/api/installer-pay"
DAY = "2031-03-05"
MONTH = "2031-03"
PAY_SETTINGS = {
    "price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": 1_000}}],
    "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
    "workers": [{"name": "가가", "aliases": [], "tax_type": "NONE"}, {"name": "나나", "aliases": [], "tax_type": "NONE"}],
}
SNAP = {"item_name": "붙박이장", "item_units": "4"}


class _Reading:
    meters, source, reason, previous_m = 5_000, "MEMORY", "", None


@pytest.fixture
def ctx(app, monkeypatch):
    monkeypatch.setattr(mv, "_default_shipment_settings",
                        lambda: {"construction_workers": ["가가", "나나"], "as_technicians": []})
    monkeypatch.setattr(mv, "_default_distance_reader", lambda db, orders, key: {o.id: _Reading() for o in orders})
    user = _make_user("ADMIN", None)
    client = app.test_client()
    _login(client, user)
    assert client.put(f"{URL}/settings", json={"base_version": 0, "settings": PAY_SETTINGS}).status_code == 200
    return client


def _order(workers=("가가", "나나"), width="1200") -> int:
    sd = {"items": [{"product_name": "붙박이장", "spec_width": width}],
          "schedule": {"construction": {"date": DAY}}, "shipment": {"construction_workers": list(workers)}}
    order = Order(received_date="2031-02-01", customer_name="손님", phone="010-0000-0000", address="서울 어딘가 1",
                  product="붙박이장", status="COMPLETED", is_erp_order=True, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return int(order.id)


def _fix(order_id, worker="가가", amount=1_500, **kw):
    body = {"kind": "OVERRIDE", "override_target": "ITEM", "override_mode": "AMOUNT", "work_date": DAY,
            "worker_name": worker, "order_id": order_id, "item_ref": "idx:0", "amount": amount, "reason": "현장 협의",
            "snapshot": dict(SNAP)}
    body.update(kw)
    return body


def _live(order_id):
    db_session.expire_all()
    rows = db_session.query(InstallerPayEntry).filter_by(voided_at=None, order_id=order_id, kind="OVERRIDE").all()
    return {r.worker_name: r for r in rows}


def test_first_fix_goes_to_everyone_who_installed_together(ctx):
    oid = _order()
    res = ctx.post(f"{URL}/entries", json=_fix(oid, together="FIRST"))
    assert res.status_code == 201, res.get_json()
    data = res.get_json()["data"]
    assert data["entry"]["worker_name"] == "가가" and [t["entry"]["worker_name"] for t in data["together"]] == ["나나"]
    live = _live(oid)
    assert set(live) == {"가가", "나나"} and {r.amount for r in live.values()} == {1_500}


def test_first_fix_rate_units_gives_same_rate_and_units(ctx):
    oid = _order()
    body = _fix(oid, together="FIRST", override_mode="RATE_UNITS", override_units="2", override_rate=800)
    body.pop("amount")
    assert ctx.post(f"{URL}/entries", json=body).status_code == 201
    live = _live(oid)
    assert {(str(r.override_units), r.override_rate, r.amount) for r in live.values()} == {("2.00", 800, 1_600)}
    assert set(live) == {"가가", "나나"}


def test_first_fix_on_zero_units_item_counts_people_without_lines(ctx):
    oid = _order(width="")   # 자수를 못 읽은 품목 — 두 분 다 줄이 없고 '자수를 못 읽음'으로만 보인다
    body = _fix(oid, together="FIRST", override_mode="RATE_UNITS", override_units="2", override_rate=800,
                snapshot={"item_name": "붙박이장", "item_units": "0"})
    body.pop("amount")
    assert ctx.post(f"{URL}/entries", json=body).status_code == 201
    assert set(_live(oid)) == {"가가", "나나"}


def test_first_after_someone_fixed_asks_to_choose(ctx):
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_fix(oid, worker="나나")).status_code == 201   # 옛 길: 한 사람만
    res = ctx.post(f"{URL}/entries", json=_fix(oid, together="FIRST"))
    assert res.status_code == 409
    assert set(_live(oid)) == {"나나"}


def test_later_fix_all_replaces_everyone(ctx):
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_fix(oid, together="FIRST")).status_code == 201
    first = {k: r.id for k, r in _live(oid).items()}
    old_ids = set(first.values())
    res = ctx.post(f"{URL}/entries", json=_fix(oid, worker="나나", amount=900, together="ALL", replaces=first["나나"]))
    assert res.status_code == 201, res.get_json()
    live = _live(oid)
    assert set(live) == {"가가", "나나"} and {r.amount for r in live.values()} == {900}
    assert not old_ids & {r.id for r in live.values()}
    voided = db_session.query(InstallerPayEntry).filter(InstallerPayEntry.id.in_(old_ids)).all()
    assert all(r.voided_at is not None for r in voided)


def test_later_fix_one_changes_only_that_person(ctx):
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_fix(oid, together="FIRST")).status_code == 201
    first = {k: r.id for k, r in _live(oid).items()}
    res = ctx.post(f"{URL}/entries", json=_fix(oid, amount=700, together="ONE", replaces=first["가가"]))
    assert res.status_code == 201, res.get_json()
    live = _live(oid)
    assert live["가가"].amount == 700 and live["나나"].amount == 1_500 and live["나나"].id == first["나나"]


def test_solo_line_and_old_requests_stay_single(ctx):
    solo = _order(workers=("가가",))
    assert ctx.post(f"{URL}/entries", json=_fix(solo, together="FIRST")).status_code == 201
    assert set(_live(solo)) == {"가가"}
    pair = _order()
    assert ctx.post(f"{URL}/entries", json=_fix(pair)).status_code == 201   # together 없음 = 지금까지와 같다
    assert set(_live(pair)) == {"가가"}


def test_bad_together_value_is_refused(ctx):
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_fix(oid, together="BOTH")).status_code == 400
    assert _live(oid) == {}


def test_closed_month_refuses_together_fix(ctx):
    oid = _order()
    db_session.add(InstallerPayStatement(month=MONTH, worker_key="가가", worker_name="가가", status="CLOSED"))
    db_session.commit()
    assert ctx.post(f"{URL}/entries", json=_fix(oid, together="FIRST")).status_code == 409
    assert _live(oid) == {}


def test_month_lines_carry_co_workers(ctx):
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_fix(oid, worker="나나")).status_code == 201
    people = ctx.get(f"{URL}/month?month={MONTH}").get_json()["data"]["people"]
    lines = {p["worker"]: ln for p in people for d in p["days"] for ln in d["lines"] if ln["order_id"] == oid}
    assert [c["worker"] for c in lines["가가"]["co_workers"]] == ["나나"]
    assert lines["가가"]["co_workers"][0]["override_entry_id"] == lines["나나"]["override_entry_id"] is not None
    assert lines["나나"]["co_workers"] == [{"worker": "가가", "override_entry_id": None}]


def _rate_fix(oid, units, **kw):
    body = _fix(oid, override_mode="RATE_UNITS", override_units=units, override_rate=800, **kw)
    body.pop("amount")
    return body


def _people(ctx, **params):
    res = ctx.get(f"{URL}/month", query_string={"month": DAY[:7], **params})
    assert res.status_code == 200, res.get_json()
    return {p["worker"]: p for p in res.get_json()["data"]["people"]}


def _shared(people):
    return {n: (ln.get("shared_units"), ln.get("shared_people")) for n, p in people.items() for d in p["days"] for ln in d["lines"]}


def test_fixed_units_change_the_before_split_total_but_not_the_money(ctx):
    """자수를 고치면 '몇 자를 몇 명이 나눔'도 고친 자수다(2027-01-01 사장님). 금액과 주문 자수는 그대로다."""
    oid = _order()
    before = _people(ctx)
    assert _shared(before) == {"가가": (None, None), "나나": (None, None)}   # 안 고친 줄은 지금 그대로
    assert ctx.post(f"{URL}/entries", json=_rate_fix(oid, "8.8", together="FIRST")).status_code == 201
    after = _people(ctx)
    assert _shared(after) == {"가가": (17.6, 2), "나나": (17.6, 2)}
    for name, person in after.items():
        line = person["days"][0]["lines"][0]
        assert (line["units"], line["amount"]) == (8.8, 7_040)
        assert line["item_units"] == before[name]["days"][0]["lines"][0]["item_units"]
    assert _shared(_people(ctx, worker="가가")) == {"가가": (17.6, 2)}   # 한 분만 골라 봐도 두 분 것을 더한다


def test_before_split_total_with_three_people_or_different_units(ctx):
    oid = _order(("가가", "나나", "다다"))
    assert ctx.post(f"{URL}/entries", json=_rate_fix(oid, "5.83", together="FIRST")).status_code == 201
    assert set(_shared(_people(ctx)).values()) == {(17.5, 3)}   # 17.5 ÷ 3 = 5.83. 더하면 17.49 지만 고칠 때 넣은 수로 보인다


def test_before_split_total_when_one_person_has_other_units(ctx):
    oid = _order()
    mine = _people(ctx)["나나"]["days"][0]["lines"][0]["units"]
    assert ctx.post(f"{URL}/entries", json=_rate_fix(oid, "10", worker="가가")).status_code == 201
    assert set(_shared(_people(ctx)).values()) == {(10 + mine, 2)}


@pytest.mark.parametrize("shared,split,meta", [
    ((17.6, 2), {"before": "17.6자", "n": 2}, "나누기 전 17.6자 ÷ 2명 → 내 몫 8.8자"),
    ((18.8, 2), None, "8.8자"),     # 두 분 자수가 다르면 나눈 셈을 적지 않는다
    ((None, None), None, "8.8자"),  # 고친 뒤의 합을 모르면 주문 자수를 대신 적지 않는다
])
def test_phone_line_shows_the_fixed_total(shared, split, meta):
    line = {"order_id": 7, "item_ref": "idx:0", "item_name": "붙박이장", "item_units": 15.6, "units": 8.8, "amount": 7_040,
            "units_overridden": True, "co_workers": [{"worker": "나나", "override_entry_id": None}],
            "shared_units": shared[0], "shared_people": shared[1]}
    [row] = _day_lines({"day": DAY, "lines": [line]}, True)
    assert row.get("split") == split and row["meta"] == f"주문 7 · {meta}"


def test_closed_month_snapshot_gets_the_fixed_total_when_everyone_is_in_it(ctx):
    """예전에 마감한 사본에는 고친 합이 없다. 같이 시공한 분이 모두 사본에 있을 때만 더해서 채운다."""
    def person(name, mates):
        line = {"order_id": 7, "item_ref": "idx:0", "units": 8.8, "item_units": 15.6, "units_overridden": True,
                "co_workers": [{"worker": m, "override_entry_id": None} for m in mates]}
        return {"worker": name, "days": [{"day": DAY, "lines": [line]}]}

    whole = [person("가가", ["나나"]), person("나나", ["가가"])]
    mv.fill_snapshot(db_session, whole, {})
    assert _shared({p["worker"]: p for p in whole}) == {"가가": (17.6, 2), "나나": (17.6, 2)}
    missing = [person("가가", ["나나", "다다"]), person("나나", ["가가", "다다"])]
    mv.fill_snapshot(db_session, missing, {})
    assert set(_shared({p["worker"]: p for p in missing}).values()) == {(None, None)}


def test_closed_day_keeps_the_fixed_total_for_the_phone(ctx):
    """폰은 일 마감할 때 굳힌 내역을 보인다. 굳힌 뒤에도 고친 자수로 나눈 글이 남아야 한다."""
    oid = _order()
    assert ctx.post(f"{URL}/entries", json=_rate_fix(oid, "8.8", together="FIRST")).status_code == 201
    frozen = day_closing._frozen_day(_people(ctx)["가가"]["days"][0])
    assert _day_lines(frozen, True)[0]["split"] == {"before": "17.6자", "n": 2}
