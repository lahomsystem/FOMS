"""설치 시공비 1-D — 달 모으기 · 읽기 API(설계서 docs/specs/2026-12-09-installer-pay_SPEC.md §5.3 · §5.5.1).

- 권한: 관리자 · 회계만(VIEWER · CS · SALES · 시공팀은 GET 도 403).
- 쿼리 수: 주문 10건과 300건이 같다.
- 휴지통 · 초안 · 취소 주문은 빠진다. AS 방문 줄은 0원 · 확인 필요. 지방 상차 줄에 표시가 붙는다.
- 설정 저장은 낡은 version 이면 409. 운임 미리 셈 · 거리 다시 재기 표시.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다. 출고 설정 읽기와 거리 읽기는 가짜 함수로 바꿔 끼운다
(``month_view._default_shipment_settings`` · ``month_view._default_distance_reader``).
"""
from __future__ import annotations

import uuid
from datetime import datetime

import pytest

from db import db_session
from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.line_types import REASON_AS_CHECK
from foms.services.installer_pay.statements import add_filled_units, person_fingerprint
from models import InstallerPayDistance, Order, SecurityLog
from tests.domains.test_auth_finance import _login, _make_user
from tests.support.query_count import count_queries

MONTH = "2031-03"
DAY = "2031-03-05"
URL = "/api/installer-pay"

PAY_SETTINGS = {
    "price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": 1_111}}],
    "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
    "workers": [{"name": "가가", "aliases": [], "tax_type": "NONE"}],
}

ALLOWED = [("ADMIN", None), ("MANAGER", "ACCOUNTING"), ("STAFF", "ACCOUNTING")]
DENIED = [("VIEWER", None), ("MANAGER", "CS"), ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION"),
          ("MANAGER", "CONSTRUCTION")]


class _Reading:
    def __init__(self, meters):
        self.meters, self.source, self.reason, self.previous_m = meters, "MEMORY", "", None


@pytest.fixture
def fakes(monkeypatch):
    """출고 설정 · 거리 읽기를 가짜로(외부 · 캐시 없이)."""
    calls = {"distance": 0}

    def shipment():
        return {"construction_workers": ["가가", "나나"], "as_technicians": ["다다"]}

    def distances(db, orders, origin_key):
        calls["distance"] += 1
        return {o.id: _Reading(5_000) for o in orders}

    monkeypatch.setattr(mv, "_default_shipment_settings", shipment)
    monkeypatch.setattr(mv, "_default_distance_reader", distances)
    return calls


def _client(app, role="ADMIN", team=None):
    user = _make_user(role, team)
    client = app.test_client()
    _login(client, user)
    return client, user


def _order(name="손님", *, status="COMPLETED", day=DAY, workers=("가가",), product="붙박이장", width="3000",
           **kw) -> Order:
    sd = {
        "items": [{"product_name": product, "spec_width": width}],
        "schedule": {"construction": {"date": day}},
        "shipment": {"construction_workers": list(workers)},
    }
    sd.update(kw.pop("sd_extra", {}))
    order = Order(received_date="2031-02-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 1",
                  product=product, status=status, is_erp_order=True, structured_data=sd, **kw)
    db_session.add(order)
    return order


def _as_order(name="에이에스", day=DAY) -> Order:
    order = Order(received_date="2031-02-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 2",
                  product="AS", status="AS_RECEIVED", is_erp_order=True,
                  structured_data={"schedule": {"as_visit": {"date": day}},
                                   "shipment": {"construction_workers": ["다다"]}})
    db_session.add(order)
    return order


def _save_settings(client, payload=None, version=0):
    return client.put(f"{URL}/settings", json={"base_version": version, "settings": payload or PAY_SETTINGS})


# --------------------------------------------------------------------------- #
# 권한
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("role, team", ALLOWED)
def test_accounting_and_admin_can_read(app, fakes, role, team):
    client, _ = _client(app, role, team)
    for path in (f"/month?month={MONTH}", "/settings"):
        resp = client.get(URL + path)
        assert resp.status_code == 200, path
        body = resp.get_json()
        assert body["success"] is True and body["error"] is None
        assert resp.headers["Cache-Control"] == "private, no-store"


@pytest.mark.parametrize("role, team", DENIED)
def test_others_get_403_even_on_reads(app, fakes, role, team):
    client, _ = _client(app, role, team)
    assert client.get(f"{URL}/month?month={MONTH}").status_code == 403
    assert client.get(f"{URL}/settings").status_code == 403
    assert _save_settings(client).status_code == 403
    assert client.post(f"{URL}/settings/freight-preview", json={"km": 100}).status_code == 403
    assert client.post(f"{URL}/distances/refresh", json={"order_ids": [1]}).status_code == 403


def test_anonymous_is_refused(app):
    assert app.test_client().get(f"{URL}/month?month={MONTH}").status_code in (401, 302)


def test_bad_month_and_day_are_400(app, fakes):
    client, _ = _client(app)
    assert client.get(f"{URL}/month?month=2031-13").status_code == 400
    assert client.get(f"{URL}/month?month={MONTH}&day=2031-04-01").status_code == 400
    assert client.get(f"{URL}/month").status_code == 200   # 빈 달 = 이번 달


# --------------------------------------------------------------------------- #
# 달 모으기
# --------------------------------------------------------------------------- #
def test_month_counts_live_orders_only(app, fakes):
    client, _ = _client(app)
    assert _save_settings(client).status_code == 200
    live = _order("산 주문")
    trashed = _order("휴지통", deleted_at=datetime(2031, 3, 1))
    draft = _order("초안", status="DRAFT")
    cancelled = _order("취소", status="CANCELLED")
    db_session.commit()
    live_id, gone = live.id, {trashed.id, draft.id, cancelled.id}

    data = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    seen = {line["order_id"] for p in data["people"] for d in p["days"] for line in d["lines"]}
    assert seen == {live_id}
    assert not gone & seen
    gaga = next(p for p in data["people"] if p["worker"] == "가가")
    line = gaga["days"][0]["lines"][0]
    assert line["category"] == "붙박이장" and line["unit_price"] == 1_111 and line["units"] == 10.0
    assert data["closed"] is False and data["settings_version"] == 1
    assert set(data["summary"]["groups"]) == {"WITHHOLD_3_3", "VAT_10", "NONE", "UNSET"}
    assert data["distances"][str(live_id)]["km"] == 5
    assert fakes["distance"] == 1


def test_as_visit_line_is_zero_and_needs_check(app, fakes):
    client, _ = _client(app)
    _save_settings(client)
    as_order = _as_order()
    db_session.commit()
    as_id = as_order.id

    data = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    dada = next(p for p in data["people"] if p["worker"] == "다다")
    as_line = dada["days"][0]["as_lines"][0]
    assert as_line["order_id"] == as_id and as_line["amount"] == 0 and as_line["confirmed"] is False
    assert REASON_AS_CHECK in as_line["checks"]
    assert any(c["reason"] == REASON_AS_CHECK and c["order_id"] == as_id for c in data["checks"])


def test_regional_loading_line_is_marked(app, fakes):
    client, _ = _client(app)
    _save_settings(client)
    near = _order("가까운 곳")
    far = _order("지방", is_regional=True, shipping_scheduled_date=DAY)
    db_session.commit()
    near_id, far_id = near.id, far.id

    data = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    flags = {line["order_id"]: line["regional"] for p in data["people"] for d in p["days"] for line in d["lines"]}
    assert flags == {near_id: False, far_id: True}


def test_worker_and_day_filters_keep_month_summary(app, fakes):
    client, _ = _client(app)
    _save_settings(client)
    _order("가 손님", workers=("가가",))
    _order("나 손님", workers=("나나",), day="2031-03-06")
    db_session.commit()

    whole = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    only = client.get(f"{URL}/month?month={MONTH}&worker=나나").get_json()["data"]
    assert [p["worker"] for p in only["people"]] == ["나나"]
    assert only["summary"] == whole["summary"]
    one_day = client.get(f"{URL}/month?month={MONTH}&day=2031-03-06").get_json()["data"]
    assert all(d["day"] == "2031-03-06" for p in one_day["people"] for d in p["days"])


# --------------------------------------------------------------------------- #
# 화면 칸: 채운 뒤 자수 · 묶음 합 · 고객 이름과 주소 · 시공 끝 거르기
# --------------------------------------------------------------------------- #
_NEW_DAY_KEYS = ("units_filled", "total", "fill_override_record", "freight_override_record")
_NEW_PERSON_KEYS = ("units_filled",)
_NEW_LINE_KEYS = ("customer_name", "address", "total", "extra_entry_ids", "override_record")


def _pure_person(fill, units=3):
    return {"worker_key": "가가", "tax_type": "NONE", "adjustments": [], "days": [{
        "day": DAY, "units": units, "fill": fill, "freight": 0, "far_km": 5, "extras_total": 0, "as_lines": [],
        "extras": [], "lines": [{"order_id": 1, "item_ref": "u1", "item_name": "장", "units": units,
                                 "unit_price": 1, "amount": 3, "checks": []}]}]}


def _without_new_keys(person):
    """새로 더한 칸만 걷어 낸 사람 사전(지문 견주기용)."""
    out = {k: v for k, v in person.items() if k not in _NEW_PERSON_KEYS}
    out["days"] = [{**{k: v for k, v in d.items() if k not in _NEW_DAY_KEYS},
                    "lines": [{k: v for k, v in ln.items() if k not in _NEW_LINE_KEYS} for ln in d.get("lines") or []],
                    "as_lines": [{k: v for k, v in a.items() if k not in _NEW_LINE_KEYS}
                                 for a in d.get("as_lines") or []]}
                   for d in person.get("days") or []]
    return out


def test_new_fields_leave_fingerprint_alone(app, fakes):
    """채운 뒤 자수 · 고객 이름 · 주소를 더해도 확인 끝 지문은 그대로다(맨 먼저 지킬 것)."""
    person = _pure_person(fill=7)
    before = person_fingerprint(person)
    add_filled_units(person)
    person["days"][0]["lines"][0].update(customer_name="아무개", address="어딘가")
    assert person["units_filled"] == 5.0
    assert person_fingerprint(person) == before

    client, _ = _client(app)
    _save_settings(client)
    _order("지문 손님", width="900")
    db_session.commit()
    data = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    gaga = next(p for p in data["people"] if p["worker"] == "가가")
    assert gaga["days"][0]["units_filled"] == 5.0 and gaga["days"][0]["lines"][0]["customer_name"] == "지문 손님"
    assert person_fingerprint(_without_new_keys(gaga)) == gaga["fingerprint"]
    assert person_fingerprint(gaga) == gaga["fingerprint"]


@pytest.mark.parametrize("fill, units, day_filled", [(7, 3, 5.0), (None, 3, 3.0), (0, 3, 3.0), (7, 6, 6.0),
                                                     (None, 0, 0.0)])
def test_units_filled_counts_five_only_when_fill_is_paid(fill, units, day_filled):
    """채움이 실제로 붙은 날만 5자로 센다 — 보류(None) · 0원으로 고친 날 · 5자 넘는 날은 원래 자수."""
    person = _pure_person(fill=fill, units=units)
    add_filled_units(person)
    assert person["days"][0]["units_filled"] == day_filled
    assert person["units_filled"] == day_filled
    assert "units_filled" not in _pure_person(fill)["days"][0]   # 원래 사전은 건드리지 않는다


def test_month_view_carries_filled_units_group_sums_and_customer(app, fakes):
    client, _ = _client(app)
    _save_settings(client)
    short = _order("짧은 날 손님", width="900")                       # 3자 → 채움이 붙는다
    long = _order("긴 날 손님", width="3000", day="2031-03-06")       # 10자
    db_session.commit()
    short_id, long_id = short.id, long.id

    data = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    gaga = next(p for p in data["people"] if p["worker"] == "가가")
    days = {d["day"]: d for d in gaga["days"]}
    assert days[DAY]["fill"] > 0 and days[DAY]["units"] == 3.0 and days[DAY]["units_filled"] == 5.0
    assert days["2031-03-06"]["units_filled"] == 10.0
    assert gaga["units_filled"] == 15.0
    line = days[DAY]["lines"][0]
    assert line["units"] == 3.0   # 줄 자수는 그대로
    assert (line["order_id"], line["customer_name"], line["address"]) == (short_id, "짧은 날 손님", "서울 어딘가 1")
    assert days["2031-03-06"]["lines"][0]["order_id"] == long_id

    summary = data["summary"]
    group = summary["groups"]["NONE"]
    assert group["people"] == 1 and group["units_filled"] == 15.0
    assert (group["construction"], group["freight"], group["extras"], group["adjustment"]) == \
           (gaga["construction"], gaga["freight"], gaga["extras"], gaga["adjustment"])
    assert (group["tax"], group["vat"]) == (0, 0)
    assert summary["units_filled"] == 15.0 and summary["construction"] == gaga["construction"]
    assert summary["groups"]["UNSET"]["units_filled"] == 0.0


def test_status_filter_keeps_done_or_not_done_lines(app, fakes):
    client, _ = _client(app)
    _save_settings(client)
    uid = str(uuid.uuid4())
    _order("끝난 손님", sd_extra={"items": [{"product_name": "붙박이장", "spec_width": "3000", "uid": uid}],
                                 "item_construction_done": {uid: {"date": DAY}}})
    _order("안 끝난 손님", workers=("나나",), day="2031-03-06")
    db_session.commit()

    whole = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    only_done = client.get(f"{URL}/month?month={MONTH}&status=done").get_json()["data"]
    not_done = client.get(f"{URL}/month?month={MONTH}&status=notdone").get_json()["data"]
    names = lambda v: {(p["worker"], ln["customer_name"], ln["done"])  # noqa: E731
                       for p in v["people"] for d in p["days"] for ln in d["lines"]}
    assert names(only_done) == {("가가", "끝난 손님", True)}
    assert names(not_done) == {("나나", "안 끝난 손님", False)}
    assert only_done["summary"] == whole["summary"]   # 숫자 칸은 달 전체 그대로
    assert client.get(f"{URL}/month?month={MONTH}&status=all").get_json()["data"]["people"] == whole["people"]
    assert client.get(f"{URL}/month?month={MONTH}&status=maybe").status_code == 400


def test_status_filter_retotals_a_mixed_day(app, fakes):
    """한 날에 끝난 줄과 안 끝난 줄이 섞이면 날 합계 · 추가는 남은 줄 것만 — 사람 합계 · summary 는 달 값 그대로."""
    client, _ = _client(app)
    _save_settings(client)
    uid = str(uuid.uuid4())
    _order("끝난 손님", sd_extra={"items": [{"product_name": "붙박이장", "spec_width": "900", "uid": uid}],
                                 "item_construction_done": {uid: {"date": DAY}}})
    _order("안 끝난 손님", width="600")
    db_session.commit()
    first_look = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    open_line = next(ln for p in first_look["people"] for d in p["days"] for ln in d["lines"] if not ln["done"])
    base = {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "reason": "계단", "extra_key": "기타"}
    on_open = client.post(f"{URL}/entries", json={**base, "order_id": open_line["order_id"],
                                                  "item_ref": open_line["item_ref"], "amount": 1_111})
    floating = client.post(f"{URL}/entries", json={**base, "amount": 2_222})
    assert {on_open.status_code, floating.status_code} == {201}, on_open.get_json()
    on_open_id, floating_id = (r.get_json()["data"]["entry"]["id"] for r in (on_open, floating))

    whole = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    whole_gaga = next(p for p in whole["people"] if p["worker"] == "가가")
    assert whole_gaga["days"][0]["extras_total"] == 3_333
    for status, done, extra_ids in (("done", True, {floating_id}), ("notdone", False, {floating_id, on_open_id})):
        view = client.get(f"{URL}/month?month={MONTH}&status={status}").get_json()["data"]
        assert view["summary"] == whole["summary"]
        gaga = next(p for p in view["people"] if p["worker"] == "가가")
        assert {k: gaga[k] for k in ("construction", "extras", "freight")} == \
               {k: whole_gaga[k] for k in ("construction", "extras", "freight")}
        day = gaga["days"][0]
        assert [ln["done"] for ln in day["lines"]] == [done] and day["as_lines"] == []
        kept = day["lines"][0]
        assert {x["entry_id"] for x in day["extras"]} == extra_ids == set(kept["extra_entry_ids"])
        assert day["extras_total"] == (3_333 if not done else 2_222)
        assert kept["total"] == kept["amount"] + (day["fill"] or 0) + (day["freight"] or 0) + day["extras_total"]
        assert day["total"] == kept["total"] < whole_gaga["days"][0]["total"]


def test_detail_cells_carry_totals_and_records(app, fakes):
    """내역 창 8칸 — 줄 · 날 합계(서버 셈), 추가 기록의 이름 · 수량 · 누른 사람 · 때, 운임 고친 기록."""
    client, user = _client(app)
    user_name = user.name
    settings = {**PAY_SETTINGS, "price_versions": [{**PAY_SETTINGS["price_versions"][0],
                                                     "extras": [{"key": "stair", "label": "계단 짐", "unit_price": 1_111}]}]}
    assert _save_settings(client, settings).status_code == 200
    _order("가 손님", width="900")
    _order("나 손님", width="300")   # 하루 4자 → 5자 채움이 붙는다
    db_session.commit()
    before = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]
    line = before["people"][0]["days"][0]["lines"][-1]
    base = {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "reason": "계단"}
    item_extra = client.post(f"{URL}/entries", json={**base, "order_id": line["order_id"], "item_ref": line["item_ref"],
                                                     "extra_key": "stair", "qty": 2, "unit_price": 1_111})
    day_extra = client.post(f"{URL}/entries", json={**base, "extra_key": "기타", "amount": 500})
    freight = client.post(f"{URL}/entries", json={"kind": "OVERRIDE", "override_target": "FREIGHT", "work_date": DAY,
                                                  "worker_name": "가가", "amount": 2_000, "reason": "길 막힘"})
    assert {item_extra.status_code, day_extra.status_code, freight.status_code} == {201}, item_extra.get_json()
    item_id, day_id = item_extra.get_json()["data"]["entry"]["id"], day_extra.get_json()["data"]["entry"]["id"]

    gaga = client.get(f"{URL}/month?month={MONTH}").get_json()["data"]["people"][0]
    day = gaga["days"][0]
    assert day["total"] == sum(ln["total"] for ln in day["lines"] + day["as_lines"])
    assert sum(d["total"] for d in gaga["days"]) == gaga["construction"] + gaga["extras"] + gaga["freight"]
    first, target = day["lines"][0], next(ln for ln in day["lines"] if ln["order_id"] == line["order_id"])
    assert item_id in target["extra_entry_ids"] and day_id in first["extra_entry_ids"]
    assert day["fill"] > 0 and first["total"] - first["amount"] >= day["fill"] + day["freight"] + 500
    extras = {x["entry_id"]: x for x in day["extras"]}
    assert (extras[item_id]["label"], extras[item_id]["qty"], extras[item_id]["amount"]) == ("계단 짐", 2.0, 2_222)
    assert (extras[day_id]["label"], extras[day_id]["qty"]) == ("기타", None)
    assert {x["created_by"] for x in extras.values()} == {user_name}
    assert all(len(x["created_at"]) == 16 for x in extras.values())   # 한국 시각 YYYY-MM-DD HH:MM
    record = day["freight_override_record"]
    assert (day["freight"], record["reason"], record["created_by"]) == (2_000, "길 막힘", user_name)
    assert day["fill_override_record"] is None and target["override_record"] is None


def _queries_for(app, n, month, version):
    client, _ = _client(app)
    _save_settings(client, version=version)
    db_session.add_all([Order(
        received_date="2031-02-01", customer_name=f"손님{i}", phone="010-0000-0000", address=f"서울 {i}",
        product="붙박이장", status="COMPLETED", is_erp_order=True,
        structured_data={"items": [{"product_name": "붙박이장", "spec_width": "1500"}],
                         "schedule": {"construction": {"date": f"{month}-{1 + i % 28:02d}"}},
                         "shipment": {"construction_workers": ["가가" if i % 2 else "나나"]}},
    ) for i in range(n)])
    db_session.commit()
    db_session.expire_all()
    resp, count = count_queries(lambda: client.get(f"{URL}/month?month={month}"))
    assert resp.status_code == 200
    lines = sum(len(d["lines"]) for p in resp.get_json()["data"]["people"] for d in p["days"])
    assert lines == n
    return count


def test_query_count_does_not_grow_with_orders(app, fakes):
    small = _queries_for(app, 10, "2031-03", 0)
    large = _queries_for(app, 300, "2031-04", 1)
    assert small == large, (small, large)


# --------------------------------------------------------------------------- #
# 설정 · 운임 미리 셈 · 거리 다시 재기
# --------------------------------------------------------------------------- #
def test_settings_save_conflict_is_409(app):
    client, user = _client(app, "STAFF", "ACCOUNTING")
    user_id = user.id
    first = _save_settings(client)
    assert first.status_code == 200 and first.get_json()["data"]["version"] == 1
    stale = _save_settings(client, version=0)
    assert stale.status_code == 409 and stale.get_json()["success"] is False
    got = client.get(f"{URL}/settings").get_json()["data"]
    assert got["version"] == 1 and got["settings"]["price_versions"][0]["rates"] == {"붙박이장": 1_111}
    logs = db_session.query(SecurityLog).filter(SecurityLog.action == "INSTALLER_PAY_SETTINGS_SAVED").all()
    assert [log.user_id for log in logs] == [user_id]


def test_settings_bad_value_is_400(app):
    client, _ = _client(app)
    bad = {"price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": -5}}]}
    assert _save_settings(client, bad).status_code == 400


def test_settings_fills_origin_coords_when_address_changes(app, monkeypatch):
    """화면은 기준 주소를 고치면 좌표를 비워 보낸다 — 서버가 찾아 채워야 운임 셈이 멈추지 않는다."""
    from foms.api.installer_pay import settings_api
    calls = []
    monkeypatch.setattr(settings_api, "_geocode", lambda addr: calls.append(addr) or (37.5, 126.5))
    client, _ = _client(app)
    payload = dict(PAY_SETTINGS, origin={"address": "가짜시 본사로 2", "lat": None, "lng": None})
    assert _save_settings(client, payload).status_code == 200
    origin = client.get(f"{URL}/settings").get_json()["data"]["settings"]["origin"]
    assert origin == {"address": "가짜시 본사로 2", "lat": 37.5, "lng": 126.5} and calls == ["가짜시 본사로 2"]
    # 좌표가 이미 있으면 다시 찾지 않는다
    payload = dict(PAY_SETTINGS, origin={"address": "가짜시 본사로 2", "lat": 37.5, "lng": 126.5})
    assert _save_settings(client, payload, version=1).status_code == 200 and calls == ["가짜시 본사로 2"]


def test_settings_origin_not_found_is_400_and_not_saved(app, monkeypatch):
    from foms.api.installer_pay import settings_api
    client, _ = _client(app)
    payload = dict(PAY_SETTINGS, origin={"address": "없는 주소", "lat": None, "lng": None})
    monkeypatch.setattr(settings_api, "_geocode", lambda addr: (None, None))
    resp = _save_settings(client, payload)
    assert resp.status_code == 400 and "위치를 찾지 못했습니다" in resp.get_json()["error"]

    def boom(addr):
        raise RuntimeError("열쇠 없음")
    monkeypatch.setattr(settings_api, "_geocode", boom)
    resp = _save_settings(client, payload)
    assert resp.status_code == 400 and "잠시 뒤" in resp.get_json()["error"]
    assert client.get(f"{URL}/settings").get_json()["data"]["version"] == 0


def test_freight_preview(app):
    client, _ = _client(app)
    rule = {"free_km": 50, "base": 2_222, "step_km": 10, "step_pay": 333}
    resp = client.post(f"{URL}/settings/freight-preview", json={"km": 49.4, "rule": rule})
    assert resp.status_code == 200 and resp.get_json()["data"] == {"km": 49, "freight": 0}
    near = client.post(f"{URL}/settings/freight-preview", json={"km": 50, "rule": rule}).get_json()["data"]
    assert near["freight"] == 2_222
    assert client.post(f"{URL}/settings/freight-preview", json={"km": "몰라"}).status_code == 400
    assert client.post(f"{URL}/settings/freight-preview",
                       json={"km": 60, "rule": {"step_km": 0}}).status_code == 400


def test_refresh_distances_marks_rows_only(app):
    client, _ = _client(app)
    assert client.post(f"{URL}/distances/refresh", json={"order_ids": [1]}).status_code == 400  # 본사 좌표 없음
    payload = dict(PAY_SETTINGS, origin={"address": "본사 어딘가", "lat": 37.1, "lng": 127.1})
    assert _save_settings(client, payload).status_code == 200
    origin_key = client.get(f"{URL}/settings").get_json()["data"]["settings"]["origin"]
    assert origin_key["lat"] == 37.1

    from foms.services.installer_pay.distance import origin_from_settings
    key = origin_from_settings({"origin": origin_key})[0]
    measured = _order("잰 곳", address_hash="h" * 64)
    waiting = _order("안 잰 곳", address_hash="w" * 64)
    db_session.add(InstallerPayDistance(origin_key=key, address_hash="h" * 64, distance_m=12_000, status="OK",
                                        attempts=2))
    db_session.commit()
    measured_id, waiting_id = measured.id, waiting.id

    resp = client.post(f"{URL}/distances/refresh", json={"order_ids": [measured_id, waiting_id, 999_999]})
    assert resp.status_code == 200
    assert resp.get_json()["data"] == {"refreshed": 1, "not_measured_yet": [waiting_id], "skipped": [999_999]}
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).filter_by(address_hash="h" * 64).one()
    assert (row.status, row.prev_distance_m, row.distance_m, row.attempts) == ("REFRESH", 12_000, 12_000, 0)
    assert client.post(f"{URL}/distances/refresh", json={"order_ids": []}).status_code == 400
    # 손으로 넣은 거리(MANUAL)는 다시 재기로 지우지 않고 skipped 로 돌려준다.
    manual = _order("손 입력 곳", address_hash="m" * 64)
    db_session.add(InstallerPayDistance(origin_key=key, address_hash="m" * 64, status="MANUAL", manual_km=7))
    db_session.commit()
    manual_id = manual.id
    resp = client.post(f"{URL}/distances/refresh", json={"order_ids": [manual_id]})
    assert resp.get_json()["data"] == {"refreshed": 0, "not_measured_yet": [], "skipped": [manual_id]}
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).filter_by(address_hash="m" * 64).one()
    assert (row.status, row.manual_km) == ("MANUAL", 7)
