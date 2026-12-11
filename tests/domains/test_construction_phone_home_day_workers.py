"""폰 시공 탭 — 이틀 시공 주문은 그날 가는 기사의 '내 일정'에만 들고, 카드 시공자 줄도 그날 사람만(사장님 2026-12-11).

최장규 기사로 열었더니 안 가는 14일에 한정훈 집이 떴다(출고 목록엔 안 뜸). 출고 목록의 ``not_my_day`` 와 같은 판정.
음성 대조군: 그날 가는 기사에겐 그대로 뜨고, 관리자(mine 아님)에겐 두 날 다 뜬다.
"""
from __future__ import annotations

from types import SimpleNamespace

from db import db_session
from foms.services.construction import phone_home as ph
from tests.domains.test_auth_finance import _make_user
from tests.domains.test_construction_phone_home import TODAY, _admin, _d, _order, db  # noqa: F401 — fixture

U1, U2, U3 = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222",
              "33333333-3333-4333-8333-333333333333")


def _installer(name: str):
    u = _make_user("STAFF", "CONSTRUCTION")
    u.name = name
    db_session.commit()
    return SimpleNamespace(id=u.id, username=u.username, name=name, role="STAFF", team="CONSTRUCTION")


def _two_day() -> int:
    """오늘(수) 가짜앞기사 · 금요일 가짜뒤기사 + 가짜행거외주 — 주문 시공자 칸엔 셋 다."""
    items = [{"uid": U1, "product_name": "가짜앞날장", "construction_date": _d(0)},
             {"uid": U2, "product_name": "가짜뒷날장", "construction_date": _d(2)},
             {"uid": U3, "product_name": "가짜행거", "construction_date": _d(2)}]
    return _order("가짜이틀집", days=[_d(0), _d(2)], items=items, extra={"shipment": {
        "construction_workers": ["가짜앞기사", "가짜뒤기사", "가짜행거외주"],
        "item_workers": {U1: ["가짜앞기사"], U2: ["가짜뒤기사"], U3: ["가짜행거외주"]}}})


def _mine(user, day):
    return ph.build_phone_home(db_session, user=user, mine_only=True, today=TODAY, selected=day)


def test_앞날_기사는_뒷날에_그_집이_안_뜨고_띠_수도_빠진다(db) -> None:
    oid = _two_day()
    me = _installer("가짜앞기사")
    friday = _mine(me, _d(2))
    assert oid not in [c["id"] for c in friday["cards"]] and friday["count"] == 0
    assert friday["week"]["days"][4]["total"] == 0  # 금요일 띠 칸
    today = _mine(me, _d(0))
    card = next(c for c in today["cards"] if c["id"] == oid)
    assert card["workers"] == ["가짜앞기사"]
    assert today["week"]["days"][4]["total"] == 0  # 오늘을 골라도 금요일 칸은 빠진 수


def test_뒷날_기사는_뒷날만_그날_사람만(db) -> None:
    oid = _two_day()
    me = _installer("가짜뒤기사")
    assert oid not in [c["id"] for c in _mine(me, _d(0))["cards"]]
    card = next(c for c in _mine(me, _d(2))["cards"] if c["id"] == oid)
    assert "가짜앞기사" not in card["workers"] and "가짜뒤기사" in card["workers"]


def test_관리자는_두_날_다(db) -> None:
    oid = _two_day()
    for day in (_d(0), _d(2)):
        home = ph.build_phone_home(db_session, user=_admin(), mine_only=False, today=TODAY, selected=day)
        assert oid in [c["id"] for c in home["cards"]]
