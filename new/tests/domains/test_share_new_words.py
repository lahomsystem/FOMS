"""알림톡 빈칸 · 보내는 번호 · 계약 번호의 날짜: 담당자 · 지방 · 브랜드 · 설정을 바꿔 가며 옛 함수와 새 함수의 답을 견준다."""

from __future__ import annotations

import datetime
import itertools

import pytest

import foms.api.share as old_share
import foms.areas.share.service.customer_target as new_target
import foms.areas.share.service.send_variables as new_words
import foms.services.orders.share_send_variables as old_words
from db import db_session
from models import Order, OrderShareToken, User

BOTH = [old_words, new_words]
STAFF = "010-0000-0001"
LISTED = "010-0000-0002"
#: 회사 설정의 실측 담당자 목록. 모양이 틀린 줄과 번호가 빈 줄을 섞는다.
SETTINGS = {"measurement_manager": ["틀린 꼴", {}, {"name": "이영희", "phone": " "},
                                    {"name": " 이영희 ", "phone": f" {LISTED} "}, {"name": "이영희", "phone": "뒤"}]}
ENV = {"SOLAPI_SENDER_PHONE_LAHOM": "02-000-0001", "SOLAPI_SENDER_PHONE_HAUD": "02-000-0002"}
_numbers = itertools.count(1)


@pytest.fixture
def staff(app):
    with app.app_context():
        for name, phone, active in [("김철수", None, True), ("김철수", STAFF, False), (" 김철수 ", f" {STAFF} ", True),
                                    ("김철수", "나중", True), ("홍길동", " ", True)]:
            db_session.add(User(username=f"share-words-{next(_numbers)}", password="x", name=name, role="STAFF",
                                sender_phone=phone, is_active=active))
        db_session.commit()
        yield


def _order(**more):
    order = Order(received_date="2026-12-16", customer_name="홍길동", phone="010-0000-0000", address="서울",
                  product="붙박이장", status="RECEIVED", **{"structured_data": {}, **more})
    db_session.add(order)
    db_session.commit()
    return order


def _answers(module, order, brand):
    pick = (lambda old, new: getattr(module, new if module is new_words else old))
    return {
        "sender": pick("_resolve_sender", "resolve_sender")(order, brand),
        **{kind: pick("_share_alimtalk_variables", "share_alimtalk_variables")(order, kind=kind, token="t", brand=brand)
           for kind in ("drawing", "estimate", "bundle")},
        "both": pick("_share_both_variables", "share_both_variables")(
            order, drawing_token="d", estimate_token="e", brand=brand),
        "consult": [pick("_share_consult_variables", "share_consult_variables")(order, kind=kind, code="c", brand=brand)
                    for kind in ("drawing", "estimate", "bundle")],
    }


def _same(monkeypatch, order, brand, env, settings=SETTINGS):
    for name in (*ENV, "SOLAPI_SENDER_PHONE", "FOMS_REGIONAL_CONTACT_PHONE_LAHOM", "FOMS_REGIONAL_CONTACT_PHONE_HAUD"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    for module in BOTH:
        monkeypatch.setattr(module, "load_erp_shipment_settings", lambda: settings)
    old, new = (_answers(module, order, brand) for module in BOTH)
    assert new == old
    return new


@pytest.mark.parametrize("brand", ["LAHOM", "HAUD", "OTHER"])
@pytest.mark.parametrize("regional", [False, True])
@pytest.mark.parametrize("env", [{}, ENV, {"SOLAPI_SENDER_PHONE": "02-000-0003"},
                                 {"FOMS_REGIONAL_CONTACT_PHONE_HAUD": "02-000-0004"}], ids=["빔", "브랜드", "옛것", "지방"])
@pytest.mark.parametrize("manager", [None, " ", "김철수", " 김철수 ", "이영희", "홍길동", "없는 사람"])
def test_every_order_gets_the_same_words(staff, monkeypatch, brand, regional, env, manager):
    _same(monkeypatch, _order(manager_name=manager, is_regional=regional), brand, env)


@pytest.mark.parametrize("manager, sender, shown", [
    ("김철수", (STAFF, "manager"), STAFF),
    ("이영희", ("02-000-0002", "brand"), LISTED),
    ("없는 사람", ("02-000-0002", "brand"), "02-000-0002"),
])
def test_whose_number_is_used(staff, monkeypatch, manager, sender, shown):
    kept = _same(monkeypatch, _order(manager_name=manager), "HAUD", ENV)
    assert kept["sender"] == sender
    assert (kept["both"]["#{담당자}"], kept["both"]["#{담당자연락처}"]) == (manager, shown)


def test_regional_order_shows_the_office(staff, monkeypatch):
    kept = _same(monkeypatch, _order(manager_name="김철수", is_regional=True), "LAHOM", ENV)
    assert kept["sender"] == ("15660792", "regional_cs")
    assert (kept["both"]["#{담당자}"], kept["both"]["#{담당자연락처}"]) == ("고객센터", "1566-0792")


@pytest.mark.parametrize("settings", [None, {}, {"measurement_manager": None}])
def test_empty_settings(staff, monkeypatch, settings):
    kept = _same(monkeypatch, _order(manager_name="이영희"), "HAUD", {}, settings)
    assert kept["sender"] == (None, None)
    assert kept["both"]["#{담당자연락처}"] == "고객센터"


@pytest.mark.parametrize("data, name", [
    (None, "고객"), ({}, "고객"), ({"parties": {"customer": {"name": " 이영희 "}}}, "이영희"),
    ({"parties": {"customer": {"name": None}}}, "고객"), ({"parties": "글"}, "고객"),
])
def test_customer_name_is_never_blank(staff, monkeypatch, data, name):
    kept = _same(monkeypatch, _order(structured_data=data), "HAUD", {})
    assert {kept[kind]["#{고객명}"] for kind in ("drawing", "estimate", "bundle", "both")} == {name}
    assert {one["#{고객명}"] for one in kept["consult"]} == {name}


def _link(order, snapshot):
    row = OrderShareToken(order_id=order.id, kind="estimate", token_hash=f"share-words-{next(_numbers)}",
                          expires_at=datetime.datetime(2099, 1, 1), snapshot=snapshot)
    db_session.add(row)
    db_session.commit()
    return row


@pytest.mark.parametrize("kept, contract_day", [({"issued_date": "2026-11-02"}, "2026-11-02"), ({"a": 1}, "2026-12-10"),
                                                (None, "2026-12-10")])
def test_contract_number_keeps_the_day_the_link_was_made(app, kept, contract_day):
    with app.app_context():
        order = _order(structured_updated_at=datetime.datetime(2026, 12, 10, 3))
        row = _link(order, kept)
        made = new_target.live_estimate_snapshot(row, order)
        assert made == old_share._live_estimate_snapshot(row, order)
        assert (made[0]["issued_date"], made[0]["contract_no_date"]) == ("2026-12-10", contract_day)


@pytest.mark.parametrize("write", ["_record_view_history", "record_view_history"])
def test_failed_record_leaves_nothing_behind(app, monkeypatch, write):
    def broken(_db, row, _snapshot, **_more):
        row.snapshot = {"쓰다 만 것": 1}
        raise RuntimeError("기록 실패")

    monkeypatch.setattr(old_share.share_history, "record_snapshot_view", broken)
    monkeypatch.setattr(new_target, "record_snapshot_view", broken)
    with app.app_context():
        row = _link(_order(), {"a": 1})
        getattr(old_share if write.startswith("_") else new_target, write)(row, {"a": 1}, "live")
        db_session.commit()
        db_session.expire_all()
        assert row.snapshot == {"a": 1}
