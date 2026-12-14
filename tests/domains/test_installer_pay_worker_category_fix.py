"""설치 시공비 — 이 한 건만 시공자 정하기(``WORKER``) · 분류 정하기(``CATEGORY``)(설계서 §5.1.9 · §5.2.3).

- 시공자가 빈 품목에 한 명을 정하면 그 사람 줄이 생기고, 두 명이면 자수를 반씩 나눈다(기존 몫 셈 그대로).
- 규칙으로 분류를 못 찾은 품목에 분류를 정하면 그날 단가표 단가로 센다.
- 금액은 늘 0. 마감한 달 · 권한 없는 사람은 거절, 같은 품목에 두 번 누르면 409, 감사 기록이 남는다.
- 되돌리면(void) 확인 필요 카드가 다시 뜬다. 정할 때 품목 이름 · 자수가 지금과 다르면 쓰지 않고 카드에 옛 번호를 싣는다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다. 출고 설정 · 거리 읽기 · 오늘 날짜는 가짜로 바꿔 끼운다.
"""
from __future__ import annotations

import copy
from datetime import date

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services import datetime_kst
from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.line_types import REASON_NO_CATEGORY, REASON_NO_WORKER, REASON_WORKERS_CHANGED
from models import InstallerPayEntry, Order, SecurityLog
from tests.domains.test_auth_finance import _login, _make_user

URL = "/api/installer-pay"
MONTH = "2031-03"
DAY = "2031-03-05"
RATE = 1_111

SETTINGS = {
    "price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": RATE, "하프장": 2_222}}],
    "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
    "workers": [{"name": "가가", "aliases": [], "tax_type": "NONE"},
                {"name": "나나", "aliases": [], "tax_type": "NONE"}],
}
DENIED = [("VIEWER", None), ("MANAGER", "CS"), ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION")]


class _Reading:
    def __init__(self, meters):
        self.meters, self.source, self.reason, self.previous_m = meters, "MEMORY", "", None


@pytest.fixture
def fakes(monkeypatch):
    """출고 설정 · 거리 읽기 · 오늘(마감할 수 있게 다음 달)을 가짜로."""
    monkeypatch.setattr(mv, "_default_shipment_settings",
                        lambda: {"construction_workers": ["가가", "나나"], "as_technicians": ["다다"]})
    monkeypatch.setattr(mv, "_default_distance_reader",
                        lambda db, orders, origin_key: {o.id: _Reading(5_000) for o in orders})
    monkeypatch.setattr(datetime_kst, "get_today_kst", lambda: date(2031, 4, 2))


def _client(app, role="ADMIN", team=None):
    user = _make_user(role, team)
    client = app.test_client()
    _login(client, user)
    return client


@pytest.fixture
def admin(app, fakes):
    client = _client(app)
    assert client.put(f"{URL}/settings", json={"base_version": 0, "settings": SETTINGS}).status_code == 200
    return client


def _order(name="손님", *, workers=(), product="붙박이장", width="3000") -> int:
    sd = {"items": [{"product_name": product, "spec_width": width}],
          "schedule": {"construction": {"date": DAY}},
          "shipment": {"construction_workers": list(workers)}}
    order = Order(received_date="2031-02-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 1",
                  product=product, status="COMPLETED", is_erp_order=True, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return int(order.id)


def _view(client):
    resp = client.get(f"{URL}/month?month={MONTH}")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _card(view, reason, order_id):
    return next((c for c in view["checks"] if c["reason"] == reason and c["order_id"] == order_id), None)


def _lines(view, order_id):
    return {p["worker"]: ln for p in view["people"] for d in p["days"] for ln in d["lines"]
            if ln["order_id"] == order_id}


def _pick(client, card, **kw):
    body = {"work_date": card["day"], "order_id": card["order_id"], "item_ref": card["item_ref"],
            "snapshot": {"item_name": card["item_name"], "item_units": card["item_units"]}, **kw}
    return client.post(f"{URL}/entries", json=body)


def _entry_id(resp):
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]["entry"]["id"]


# --------------------------------------------------------------------------- #
# 시공자 정하기
# --------------------------------------------------------------------------- #
def test_one_worker_fills_the_empty_item(admin):
    order_id = _order()
    card = _card(_view(admin), REASON_NO_WORKER, order_id)
    assert card is not None and card["entry_id"] is None
    entry_id = _entry_id(_pick(admin, card, kind="WORKER", workers=["가가"], reason="현장 확인"))

    view = _view(admin)
    assert _card(view, REASON_NO_WORKER, order_id) is None
    line = _lines(view, order_id)["가가"]
    assert (line["units"], line["unit_price"], line["amount"]) == (10.0, RATE, 10 * RATE)
    assert line["workers_picked"] is True and line["worker_pick_entry_id"] == entry_id
    assert line["checks"] == []
    row = db_session.get(InstallerPayEntry, entry_id)
    assert (row.amount, row.worker_name, row.snapshot["workers"]) == (0, None, ["가가"])
    log = db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_ENTRY_CREATED", target_id=entry_id).one()
    assert log.detail["workers"] == ["가가"]


def test_pick_fills_item_whose_workers_were_cleared_by_as(admin):
    """사장님 답(12-10): AS 접수가 시공자 칸을 비운 품목(시공자 바뀜)도 고른 사람 몫으로 들어간다."""
    order_id = _order("에이에스")
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd["as_lifecycle"] = {"cycles": [{"cycle_id": "c1", "pre_register": {
        "construction_workers": {"before": ["가가"], "after": []}}}]}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    card = _card(_view(admin), REASON_WORKERS_CHANGED, order_id)
    assert card is not None and not card.get("worker")
    _entry_id(_pick(admin, card, kind="WORKER", workers=["나나"], reason="본 시공은 나나"))

    view = _view(admin)
    assert _card(view, REASON_WORKERS_CHANGED, order_id) is None
    line = _lines(view, order_id)["나나"]
    assert line["workers_picked"] is True and line["checks"] == []


def test_two_workers_split_the_item_in_half(admin):
    order_id = _order()
    card = _card(_view(admin), REASON_NO_WORKER, order_id)
    entry_id = _entry_id(_pick(admin, card, kind="WORKER", workers=["가가", "나나", "가가"]))
    assert db_session.get(InstallerPayEntry, entry_id).snapshot["workers"] == ["가가", "나나"]

    lines = _lines(_view(admin), order_id)
    assert set(lines) == {"가가", "나나"}
    assert {w: (ln["units"], ln["amount"]) for w, ln in lines.items()} == \
           {"가가": (5.0, 5 * RATE), "나나": (5.0, 5 * RATE)}


def test_worker_pick_refuses_bad_names(admin):
    order_id = _order()
    card = _card(_view(admin), REASON_NO_WORKER, order_id)
    assert _pick(admin, card, kind="WORKER", workers=[]).status_code == 400
    assert _pick(admin, card, kind="WORKER", workers=["없는분"]).status_code == 400
    assert _pick(admin, card, kind="WORKER", workers=[f"사람{i}" for i in range(7)]).status_code == 400
    assert _pick(admin, card, kind="WORKER", workers=["가가"], snapshot={}).status_code == 400


def test_double_click_is_409_and_void_brings_the_card_back(admin):
    order_id = _order()
    card = _card(_view(admin), REASON_NO_WORKER, order_id)
    entry_id = _entry_id(_pick(admin, card, kind="WORKER", workers=["가가"]))
    assert _pick(admin, card, kind="WORKER", workers=["나나"]).status_code == 409

    resp = admin.post(f"{URL}/entries/{entry_id}/void", json={"reason": "잘못 고름"})
    assert resp.status_code == 200, resp.get_json()
    log = db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_ENTRY_VOIDED", target_id=entry_id).one()
    assert log.detail["workers"] == ["가가"]
    view = _view(admin)
    assert _card(view, REASON_NO_WORKER, order_id) is not None and _lines(view, order_id) == {}


def test_changed_item_drops_the_pick_and_carries_the_old_id(admin):
    order_id = _order()
    card = _card(_view(admin), REASON_NO_WORKER, order_id)
    old_id = _entry_id(_pick(admin, card, kind="WORKER", workers=["가가"]))

    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd["items"][0]["spec_width"] = "900"   # 자수가 바뀌었다
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()

    view = _view(admin)
    again = _card(view, REASON_NO_WORKER, order_id)
    assert again is not None and again["entry_id"] == old_id and _lines(view, order_id) == {}
    assert _pick(admin, again, kind="CATEGORY", category="붙박이장", replaces=old_id).status_code == 400
    new_id = _entry_id(_pick(admin, again, kind="WORKER", workers=["나나"], replaces=old_id))
    assert db_session.get(InstallerPayEntry, old_id).voided_at is not None
    line = _lines(_view(admin), order_id)["나나"]
    assert (line["units"], line["worker_pick_entry_id"]) == (3.0, new_id)


def test_pick_replaces_the_names_in_a_filled_item(admin):
    """사장님 12-14 "시공자 바꾸거나": 시공자 칸이 찼어도 정해 둔 시공자로 이 품목만 바꾼다(주문 원본은 그대로)."""
    order_id = _order(workers=("나나",))
    line = _lines(_view(admin), order_id)["나나"]
    card = {"day": DAY, "order_id": order_id, "item_ref": line["item_ref"], "item_name": line["item_name"],
            "item_units": "10"}
    entry_id = _entry_id(_pick(admin, card, kind="WORKER", workers=["가가"]))
    lines = _lines(_view(admin), order_id)
    assert set(lines) == {"가가"} and lines["가가"]["worker_pick_entry_id"] == entry_id
    assert lines["가가"]["amount"] == 10 * RATE
    assert db_session.get(Order, order_id).structured_data["shipment"]["construction_workers"] == ["나나"]

    again = _entry_id(_pick(admin, card, kind="WORKER", workers=["가가", "나나"], replaces=entry_id))
    lines = _lines(_view(admin), order_id)
    assert {w: (ln["units"], ln["worker_pick_entry_id"]) for w, ln in lines.items()} == \
           {"가가": (5.0, again), "나나": (5.0, again)}


# --------------------------------------------------------------------------- #
# 시공자 지우기(이 품목은 시공비에서 뺀다)
# --------------------------------------------------------------------------- #
def _cleared_rows(view, order_id):
    return {p["worker"]: c for p in view["people"] for c in p.get("cleared") or [] if c["order_id"] == order_id}


def test_cleared_pick_drops_the_line_and_undo_brings_it_back(admin):
    keep = _order("다른 손님", workers=("나나",))
    order_id = _order(workers=("나나",))
    line = _lines(_view(admin), order_id)["나나"]
    card = {"day": DAY, "order_id": order_id, "item_ref": line["item_ref"], "item_name": line["item_name"],
            "item_units": "10"}
    entry_id = _entry_id(_pick(admin, card, kind="WORKER", workers=[], cleared=True, reason="잘못 적힌 사람"))
    row = db_session.get(InstallerPayEntry, entry_id)
    assert row.snapshot["workers"] == [] and row.snapshot["cleared"] is True
    log = db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_ENTRY_CREATED", target_id=entry_id).one()
    assert log.detail["cleared"] is True

    view = _view(admin)
    assert _lines(view, order_id) == {} and _card(view, REASON_NO_WORKER, order_id) is None
    shown = _cleared_rows(view, order_id)["나나"]
    assert (shown["item_name"], shown["workers"], shown["entry_id"], shown["customer_name"]) == \
           ("붙박이장", ["나나"], entry_id, "손님")
    assert _lines(view, keep), "같은 날 다른 품목은 그대로"

    assert admin.post(f"{URL}/entries/{entry_id}/void", json={"reason": "되돌림"}).status_code == 200
    view = _view(admin)
    assert set(_lines(view, order_id)) == {"나나"} and _cleared_rows(view, order_id) == {}


def test_cleared_pick_needs_the_cleared_flag_and_no_names(admin):
    order_id = _order(workers=("나나",))
    line = _lines(_view(admin), order_id)["나나"]
    card = {"day": DAY, "order_id": order_id, "item_ref": line["item_ref"], "item_name": line["item_name"],
            "item_units": "10"}
    assert _pick(admin, card, kind="WORKER", workers=[]).status_code == 400
    assert _pick(admin, card, kind="WORKER", workers=[], cleared="yes").status_code == 400
    assert _pick(admin, card, kind="WORKER", workers=["가가"], cleared=True).status_code == 400
    _entry_id(_pick(admin, card, kind="WORKER", cleared=True))


# --------------------------------------------------------------------------- #
# 분류 정하기
# --------------------------------------------------------------------------- #
def test_category_pick_prices_the_line(admin):
    order_id = _order("분류 손님", workers=("가가",), product="이름모를장")
    view = _view(admin)
    card = _card(view, REASON_NO_CATEGORY, order_id)
    assert card is not None and card["entry_id"] is None
    assert _pick(admin, card, kind="CATEGORY", category="없는분류").status_code == 400
    entry_id = _entry_id(_pick(admin, card, kind="CATEGORY", category="붙박이장"))

    view = _view(admin)
    assert _card(view, REASON_NO_CATEGORY, order_id) is None
    line = _lines(view, order_id)["가가"]
    assert (line["category"], line["unit_price"], line["amount"]) == ("붙박이장", RATE, 10 * RATE)
    assert line["category_picked"] is True and line["category_pick_entry_id"] == entry_id
    log = db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_ENTRY_CREATED", target_id=entry_id).one()
    assert log.detail["category"] == "붙박이장"
    assert _pick(admin, card, kind="CATEGORY", category="하프장").status_code == 409


def test_category_pick_with_old_name_is_dropped(admin):
    order_id = _order("분류 손님", workers=("가가",), product="이름모를장")
    card = _card(_view(admin), REASON_NO_CATEGORY, order_id)
    old_id = _entry_id(_pick(admin, {**card, "item_name": "다른 이름"}, kind="CATEGORY", category="붙박이장"))
    again = _card(_view(admin), REASON_NO_CATEGORY, order_id)
    assert again is not None and again["entry_id"] == old_id


# --------------------------------------------------------------------------- #
# 마감 · 권한
# --------------------------------------------------------------------------- #
def test_closed_month_refuses_picks(admin):
    order_id = _order(workers=("가가",))
    line = _lines(_view(admin), order_id)["가가"]
    for p in _view(admin)["people"]:
        resp = admin.put(f"{URL}/checks", json={"month": MONTH, "worker_key": p["worker_key"], "checked": True,
                                                "fingerprint": p["fingerprint"]})
        assert resp.status_code == 200, resp.get_json()
    assert admin.post(f"{URL}/closings", json={"month": MONTH}).status_code == 201
    card = {"day": DAY, "order_id": order_id, "item_ref": line["item_ref"], "item_name": line["item_name"],
            "item_units": "10"}
    assert _pick(admin, card, kind="WORKER", workers=["나나"]).status_code == 409
    assert _pick(admin, card, kind="CATEGORY", category="하프장").status_code == 409


@pytest.mark.parametrize("role, team", DENIED)
def test_others_cannot_pick(app, admin, role, team):
    order_id = _order()
    card = _card(_view(admin), REASON_NO_WORKER, order_id)
    other = _client(app, role, team)
    assert _pick(other, card, kind="WORKER", workers=["가가"]).status_code == 403
    assert _pick(other, card, kind="CATEGORY", category="붙박이장").status_code == 403
