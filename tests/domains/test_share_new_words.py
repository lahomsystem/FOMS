"""알림톡 빈칸과 보내는 번호: 담당자 · 지방 · 브랜드 · 설정을 바꿔 가며 옛 함수와 새 함수의 답을 견준다."""

from __future__ import annotations

import itertools

import pytest

import foms.areas.share.service.send_variables as new_words
import foms.services.orders.share_send_variables as old_words
from db import db_session
from models import Order, User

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
