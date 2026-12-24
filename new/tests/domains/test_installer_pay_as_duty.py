"""설치 시공비 — AS 담당 시공팀 계정은 열린 달 목록에서 뺀다(사장님 12-22).

이름 · 단가는 모두 지어낸 값이다.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.installer_pay.as_duty import as_duty_keys
from foms.services.installer_pay.home_card import home_pay_card
from models import Order, User
from tests.domains.test_auth_finance import _make_user
from tests.domains.test_installer_pay_ticks import DAY, MONTH, URL, _client, _settings, fakes  # noqa: F401


def _installer(name, as_duty, team="CONSTRUCTION", active=True) -> int:
    user = _make_user("STAFF", team)
    user = db_session.get(User, int(user.id))
    user.name, user.as_installer, user.is_active = name, as_duty, active
    db_session.commit()
    return int(user.id)


def _order(workers) -> None:
    db_session.add(Order(
        received_date="2031-02-01", customer_name="손님", phone="010-0000-0000", address="서울 어딘가 1",
        product="붙박이장", status="COMPLETED", is_erp_order=True,
        structured_data={"items": [{"product_name": "붙박이장", "spec_width": "3000"}],
                         "schedule": {"construction": {"date": DAY}}, "shipment": {"construction_workers": workers}}))
    db_session.commit()


@pytest.fixture
def client(app, fakes):  # noqa: F811
    c, _user = _client(app)
    settings = _settings()
    settings["workers"].append({"name": "나나", "aliases": ["나나옛"], "tax_type": "NONE"})
    assert c.put(f"{URL}/settings", json={"base_version": 0, "settings": settings}).status_code == 200
    _order(["가가", "나나"])
    _order(["나나"])
    return c


def _month(client):
    return client.get(f"{URL}/month?month={MONTH}").get_json()["data"]


def test_as_duty_leaves_list_sum_and_closing_but_partner_share_stays(client):
    before = _month(client)
    assert {p["worker"] for p in before["people"]} == {"가가", "나나"}
    gaga = next(p for p in before["people"] if p["worker"] == "가가")
    uid = _installer("나나", True)
    after = _month(client)
    assert [p["worker"] for p in after["people"]] == ["가가"]
    assert after["people"][0]["total"] == gaga["total"] == after["summary"]["total"]
    assert after["closing"]["people"] == 1
    assert not [c for c in after["checks"] if c["worker"] == "나나"]
    db_session.get(User, uid).as_installer = None   # 칸을 끄면 다시 나온다
    db_session.commit()
    assert {p["worker"] for p in _month(client)["people"]} == {"가가", "나나"}


def _keys(workers=()):
    return as_duty_keys(db_session, {"workers": list(workers)}, lambda n: "나나" if n == "나나옛" else n)


def test_who_is_as_duty(app):
    assert _keys() == frozenset()
    _installer("나나옛", True)                       # 옛 이름도 지금 이름으로
    _installer("다다", True, team="SALES")           # 시공팀이 아니면 칸이 남아 있어도 뜻이 없다
    assert _keys() == {"나나"}
    normal = _installer("나나", None)                # 같은 이름의 일반 기사님이 있으면 빼지 않는다
    assert _keys() == frozenset()
    db_session.get(User, normal).is_active = False   # 끈 계정은 보지 않는다
    db_session.commit()
    assert _keys() == {"나나"}


def test_linked_account_wins_over_name(app):
    duty, normal = _installer("나나", True), _installer("라라", None)
    assert _keys([{"name": "나나", "user_id": normal}]) == frozenset()
    assert _keys([{"name": "마마", "user_id": duty}]) == {"나나", "마마"}


def test_phone_home_card_hidden_for_as_duty():
    user = SimpleNamespace(id=1, partner_org_id=None, team="CONSTRUCTION", as_installer=True)
    assert home_pay_card(None, user) is None
