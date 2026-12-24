"""폰 출고 목록 줄 — 이틀 시공 주문은 그날 사람만, 기사님 목록 줄엔 외주 시공 표시 없음(사장님 2026-12-11).

- '목록 줄도 그날 사람만': 시공자 줄은 그날 품목의 품목 시공자(세부 창과 같은 규칙). 앞날만 가는 기사의 '내 주문'에는
  뒷날 줄이 없다(음성 대조군: 뒷날 기사에겐 뒷날만, 담당 영업에겐 두 날 다).
- '기사님 화면 목록 줄에서만 빼기': 시공팀 기사 목록 줄엔 '외주 시공' 배지 · '외주 …' 이름이 없다(대조군: 영업은 그대로).
"""
from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order
from tests.domains.test_shipment_phone_mine import (  # noqa: F401 — autouse fixture 포함
    URL, _d, _get, _login, _order, _reset_cache, _row, _rows, _section, _seed,
)

U1 = "11111111-1111-4111-8111-111111111111"
U2 = "22222222-2222-4222-8222-222222222222"
U3 = "33333333-3333-4333-8333-333333333333"


def _two_day_order() -> int:
    """앞날 가짜박기사 · 뒷날 가짜최기사 + 가짜행거외주(외주 시공) — 주문 시공자 칸엔 셋 다."""
    oid = _order("가짜이틀집", days=(_d(2), _d(5)), manager="가짜남의영업",
                 workers=("가짜박기사", "가짜최기사", "가짜행거외주"), items=[
                     {"uid": U1, "product_name": "가짜앞날장", "spec_width": "2700", "quantity": 1, "construction_date": _d(2)},
                     {"uid": U2, "product_name": "가짜뒷날장", "spec_width": "1800", "quantity": 1, "construction_date": _d(5)},
                     {"uid": U3, "product_name": "가짜행거", "spec_width": "900", "quantity": 1, "construction_date": _d(5)},
                 ])
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["item_workers"] = {U1: ["가짜박기사"], U2: ["가짜최기사"], U3: ["가짜행거외주"]}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return oid


def test_앞날_기사의_내_주문엔_뒷날_줄이_없다(app, client, monkeypatch):
    _seed()
    oid = _two_day_order()
    _login(client, monkeypatch, team="CONSTRUCTION", name="가짜박기사")
    sec = _section(_get(client, URL))
    assert _rows(sec).count("가짜이틀집") == 1
    first = _row(sec, oid, _d(2))
    assert "가짜박기사" in first and "가짜최기사" not in first and "외주" not in first
    assert f"date={_d(5)}" not in sec.split(f'data-ship-ph-row="{oid}"', 1)[1].split("</button>")[0]


def test_뒷날_기사는_뒷날만_외주_표시는_빠진다(app, client, monkeypatch):
    _seed()
    oid = _two_day_order()
    _login(client, monkeypatch, team="CONSTRUCTION", name="가짜최기사")
    sec = _section(_get(client, URL))
    assert _rows(sec).count("가짜이틀집") == 1
    second = _row(sec, oid, _d(5))
    assert "가짜최기사" in second and "가짜박기사" not in second
    assert "가짜행거외주" not in second and 'data-sep-kind="outsource"' not in second


def test_담당_영업은_두_날_다_외주_표시도_그대로(app, client, monkeypatch):
    _seed()
    oid = _two_day_order()
    _login(client, monkeypatch, name="가짜남의영업")
    sec = _section(_get(client, URL))
    assert _rows(sec).count("가짜이틀집") == 2
    first, second = _row(sec, oid, _d(2)), _row(sec, oid, _d(5))
    assert "가짜박기사" in first and "가짜최기사" not in first
    assert "가짜최기사" in second and "외주 가짜행거외주" in second
