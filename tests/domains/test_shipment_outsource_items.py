"""외주 시공 품목 따로 표시(사장님 2026-12-11 '따로 표시').

한 집에 우리 품목과 외주 품목(시공자가 모두 '외주 시공' 이름)이 섞이면:
- 상차 칸: 외주 품목은 공장 대신 '외주'로 적고, 들르는 곳 · 상차 순서 · 하루치 셈에서 뺀다(우리 공장에서 만들지 않는다).
- 패킹 기본 목록: 외주 품목 줄을 만들지 않는다.
- 카드 · 세부 창 시공자 줄: 우리 시공자만 적고 외주 이름은 끝에 '외주 …'로 따로.
대조군 — 협력사 시공 품목은 우리 공장에서 만들므로 그대로 공장으로 적고 상차 · 패킹에 든다. 이름 · 주소는 지어낸 값.
"""
from __future__ import annotations

from db import db_session
from foms.services.shipment.item_workers import outsource_refs, split_outsource
from models import Order
from tests.domains.test_shipment_phone_schedule import SETTINGS, _d, _get, _login, _order, _seed, _sheet

UID_OURS = "a" * 8 + "-0000-0000-0000-" + "0" * 12
UID_OUT = "b" * 8 + "-0000-0000-0000-" + "0" * 12
SEP_MAP = {"가짜부산지사": "partner", "가짜행거외주": "outsource"}


def _mixed(other: str = "가짜행거외주") -> int:
    """우리 품목(가짜장 · 가짜박기사) + 다른 품목(가짜행거 · ``other``) 한 집."""
    oid = _order("가짜섞임", workers=["가짜박기사", other])
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["items"] = [{"uid": UID_OURS, "product_name": "가짜장", "spec_width": "2700", "quantity": 1},
                   {"uid": UID_OUT, "product_name": "가짜행거", "spec_width": "1200", "quantity": 1}]
    shipment = dict(sd["shipment"])
    shipment["item_workers"] = {UID_OURS: ["가짜박기사"], UID_OUT: [other]}
    sd["shipment"] = shipment
    order.structured_data = sd
    db_session.commit()
    return oid


def test_외주_품목_참조와_이름_가르기():
    sd = {"items": [{"uid": UID_OURS, "product_name": "가"}, {"uid": UID_OUT, "product_name": "나"}],
          "shipment": {"construction_workers": ["가짜박기사", "가짜행거외주"],
                       "item_workers": {UID_OURS: ["가짜박기사"], UID_OUT: ["가짜행거외주"]}}}
    assert outsource_refs(sd, SEP_MAP) == frozenset({UID_OUT})
    assert outsource_refs(sd, {}) == frozenset()
    # 대조군 — 협력사는 외주가 아니다.
    sd["shipment"]["item_workers"][UID_OUT] = ["가짜부산지사"]
    assert outsource_refs(sd, SEP_MAP) == frozenset()
    assert split_outsource(["가짜박기사", "가짜행거외주", "가짜부산지사"], SEP_MAP) == (["가짜박기사", "가짜부산지사"], ["가짜행거외주"])


def test_세부_창_상차는_외주를_따로_적고_한_곳으로_센다(app, client, monkeypatch):
    _seed()
    oid = _mixed()
    _login(client, monkeypatch, on=True, team="CONSTRUCTION")
    body = _sheet(client, oid, _d(0))
    load = body[body.index("data-ship-load"):body.index("</section>", body.index("data-ship-load"))]
    assert "가짜행거" in load and 'data-sep-kind="outsource">외주</span>' in load
    assert "1공장 한 곳" in load
    assert load.count("ship-load-chip") == 1  # 공장 칩은 우리 품목 하나에만
    # 시공자 줄 — 우리 시공자 뒤에 '외주 …'
    assert "가짜박기사 · 외주 가짜행거외주</b>" in body


def test_세부_창_고치는_사람도_외주_품목엔_상차_단추가_없다(app, client, monkeypatch):
    _seed()
    oid = _mixed()
    _login(client, monkeypatch, on=True, team="CS")
    body = _sheet(client, oid, _d(0))
    load = body[body.index("data-ship-load"):body.index("</section>", body.index("data-ship-load"))]
    assert "외주에서 따로 시공해요" in load
    assert UID_OUT not in load and UID_OURS in load  # 단추 · 전부 싣기 참조에 외주 품목이 없다


def test_협력사_품목은_그대로_공장으로_적는다(app, client, monkeypatch):
    _seed()
    oid = _mixed("가짜부산지사")
    _login(client, monkeypatch, on=True, team="CONSTRUCTION")
    body = _sheet(client, oid, _d(0))
    load = body[body.index("data-ship-load"):body.index("</section>", body.index("data-ship-load"))]
    assert 'data-sep-kind="outsource">외주</span>' not in load
    assert load.count("ship-load-chip") == 2


def test_패킹_기본_목록에서_외주_품목이_빠진다(app, client, monkeypatch):
    _seed()
    oid = _mixed()
    _login(client, monkeypatch, on=True, team="CS")
    resp = client.get(f"/api/erp/shipment/packing/{oid}")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    labels = [it["label"] for it in resp.get_json()["data"]["items"]]
    assert labels and all("가짜장" in lb for lb in labels)
    assert not any("가짜행거" in lb for lb in labels)


def test_찾기_카드_시공자_줄은_외주를_끝에_따로(app, client, monkeypatch):
    _seed()
    _mixed()
    _login(client, monkeypatch, on=True, team="CS")
    body = _get(client, "/erp/shipment?q=가짜섞임")
    assert "가짜박기사 · 외주 가짜행거외주" in body


def test_설정_뜻이_시험과_같다():
    assert {e["name"]: e["kind"] for e in SETTINGS["separate_installers"]} == SEP_MAP


def test_이틀_나눠_시공하면_상차엔_그날_제품만(app, client, monkeypatch):
    """시공일이 나뉜 주문(11일 · 14일) — 폰 세부 창 상차 칸은 연 날짜에 시공하는 제품만 싣는다(사장님 2026-12-11)."""
    _seed()
    oid = _order("가짜이틀", workers=["가짜박기사"], cons=f"{_d(0)}, {_d(3)}")
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["items"] = [{"uid": UID_OURS, "product_name": "가짜첫날장", "spec_width": "2700", "quantity": 1, "construction_date": _d(0)},
                   {"uid": UID_OUT, "product_name": "가짜둘째날장", "spec_width": "1200", "quantity": 1, "construction_date": _d(3)}]
    order.structured_data = sd
    db_session.commit()
    _login(client, monkeypatch, on=True, team="CONSTRUCTION")
    for day, shown, hidden in ((_d(0), "가짜첫날장", "가짜둘째날장"), (_d(3), "가짜둘째날장", "가짜첫날장")):
        body = _sheet(client, oid, day)
        load = body[body.index("data-ship-load"):body.index("</section>", body.index("data-ship-load"))]
        assert shown in load and hidden not in load, day
        assert load.count("ship-load-chip") == 1


def test_이틀_나눠_시공하면_패킹_수와_담당_줄도_그날_것만(app, client, monkeypatch):
    """패킹 개수 · 담당 시공 줄도 연 날짜 제품 기준(사장님 2026-12-11) — 첫날 제품 1개(3줄), 둘째 날 제품 2개(6줄)."""
    _seed()
    oid = _order("가짜이틀", workers=["가짜박기사", "가짜최기사"], cons=f"{_d(0)}, {_d(3)}", stage="CONSTRUCTION")
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    uid3 = "c" * 8 + "-0000-0000-0000-" + "0" * 12
    sd["items"] = [{"uid": UID_OURS, "product_name": "가짜첫날장", "spec_width": "2700", "quantity": 1, "construction_date": _d(0)},
                   {"uid": UID_OUT, "product_name": "가짜둘째날장", "spec_width": "1200", "quantity": 1, "construction_date": _d(3)},
                   {"uid": uid3, "product_name": "가짜둘째날선반", "spec_width": "900", "quantity": 1, "construction_date": _d(3)}]
    shipment = dict(sd["shipment"])
    shipment["item_workers"] = {UID_OURS: ["가짜박기사"], UID_OUT: ["가짜최기사"], uid3: ["가짜최기사"]}
    sd["shipment"] = shipment
    order.structured_data = sd
    db_session.commit()
    _login(client, monkeypatch, on=True, team="CS")
    first, second = _sheet(client, oid, _d(0)), _sheet(client, oid, _d(3))
    assert "0/3" in first and "0/9" not in first
    assert "0/6" in second
    assert "시공<b>가짜박기사</b>" in first and "시공<b>가짜최기사</b>" in second
    # 패킹 목록 창도 그날 것만(사장님 2026-12-11) — 단추가 날짜를 넘기고, API 는 그날 줄만 · 날짜 없으면 전부.
    assert f'data-date="{_d(0)}"' in first
    day1 = client.get(f"/api/erp/shipment/packing/{oid}?date={_d(0)}").get_json()["data"]
    every = client.get(f"/api/erp/shipment/packing/{oid}").get_json()["data"]
    assert day1["total"] == 3 and all(r["key"].startswith("item0_") for r in day1["items"])
    assert every["total"] == 9
    _login(client, monkeypatch, on=True, team="CONSTRUCTION")  # 체크 저장은 시공팀 몫
    saved = client.post(f"/api/erp/shipment/packing/{oid}?date={_d(3)}",
                        json={"updates": [{"key": "item1_body", "checked": True}]}).get_json()
    assert saved["success"], saved
    assert saved["data"]["total"] == 6 and saved["data"]["checked_count"] == 1
    assert client.get(f"/api/erp/shipment/packing/{oid}").get_json()["data"]["total"] == 9
