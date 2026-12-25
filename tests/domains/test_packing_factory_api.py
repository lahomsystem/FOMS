"""출고 패킹 공장마다 — API · 자료 규칙(설계서 2026-11-23 '승인 때 고친 것' 6 ② ③, 3단계 ⑦ B). 이름은 모두 지어낸 값이다.

* 2공장 장이 섞인 주문만 공장 꼴: 공장마다 [도면 한 장 = 한 줄 · "철물 · 기타" 한 줄 · 더한 줄], 열쇠 = 시트 신원(직접 올린 파일 = 저장 key).
* 공장마다 [N공장 상차 완료](그 공장 줄을 모두 체크해야), 둘째 공장이 되는 순간 출발 보고(departed_at) 처리.
* 생산팀 파트 계정 · 반장은 자기 공장 줄만, 시공 · 출고 · 관리자는 둘 다. 1공장뿐인 주문은 지금 목록 그대로(1공장 몫).
* 바뀌는 경우: 옛 꼴 패킹이 있는 주문에 2공장이 생김(안내 · 기록 남김) · 섞인 주문이 1공장만 됨(공장 꼴 그대로) · 장이 늘거나 줆.

되돌리면 실패: 남의 공장 줄을 받음 · 한 공장만 상차했는데 출발 보고 · 새 장이 와도 상차 완료가 살아 있음 · 옛 체크 기록을 지움 ·
1공장뿐인 주문 응답이 바뀜 · 생산팀 매니저 GET 403.
"""
from __future__ import annotations

import copy
import itertools
import json
import re

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.api.shipment import packing as old
from foms.areas.packing.routes import api as new
from foms.services.construction.tablet_first import _packing_fields
from foms.services.datetime_kst import format_datetime_kst
from foms.services.erp_display import get_today_kst
from foms.services.shipment import packing_factory as pf
from models import Order, OrderEvent, User

_seq = itertools.count(1)
URL = "/api/erp/shipment/packing/{}"


def _user(client, *, role="STAFF", team="CONSTRUCTION", name=None, parts=None, lead=False, factory=None) -> User:
    n = next(_seq)
    u = User(username=f"pf-{n}", password=generate_password_hash("x"), role=role, team=team, name=name or f"가짜{n}",
             is_active=True)
    if parts:
        u.production_part = parts[0]
        u.production_parts = list(parts)
    if lead:
        u.production_lead = True
    if factory == 2:
        u.production_factory = 2
    db_session.add(u)
    db_session.commit()
    with client.session_transaction() as s:
        s["user_id"], s["username"], s["role"] = u.id, u.username, u.role
    return u


def _sd(*, n=5, f2=(3, 4), packing=None, direct=0) -> dict:
    code = f"o{next(_seq)}"
    files = [{"key": f"orders/x/drawing/{code}_{j}.png", "filename": f"{code}-도면{j + 1}.png", "sheet_id": f"{code}-s{j}"}
             for j in range(n)]
    files += [{"key": f"orders/x/up/{code}_{j}.pdf", "filename": f"현장사진{j + 1}.pdf"} for j in range(direct)]
    sd = {"workflow": {"stage": "CONSTRUCTION"}, "items": [{"product_name": "붙박이장"}, {"product_name": "화장대"}],
          "drawing_current_files": files,
          "drawing_wizard": {"sheets": [{"id": f"{code}-s{j}", "name": f"방{j}", "product_index": 0 if j < 3 else 1}
                                        for j in range(n)]}}
    if f2:
        sd["drawing_factory"] = {"sheets": {f"{code}-s{j}": 2 for j in f2}, "files": {}}
    if packing is not None:
        sd["shipment"] = {"packing": packing}
    return sd


def _order(sd: dict) -> int:
    today = get_today_kst().isoformat()
    o = Order(received_date=today, customer_name="가짜고객", phone="010-0000-0000", address="가짜시", product="붙박이장",
              status="CONSTRUCTION", scheduled_date=today, is_erp_order=True, erp_stage_code="CONSTRUCTION", structured_data=sd)
    db_session.add(o)
    db_session.commit()
    return o.id


def _fresh(oid: int) -> dict:
    db_session.remove()
    return db_session.get(Order, oid).structured_data


def _keys(data: dict, factory: int, kind: str | None = None) -> list[str]:
    return [i["key"] for i in data["items"] if i["factory"] == factory and (kind is None or i["kind"] == kind)]


def _check(client, oid: int, keys: list[str], on: bool = True):
    return client.post(URL.format(oid), json={"updates": [{"key": k, "checked": on} for k in keys]})


# --------------------------------------------------------------------------- #
# 줄 모양
# --------------------------------------------------------------------------- #
def test_mixed_order_groups_sheet_lines_and_hardware(client):
    _user(client, role="ADMIN", team="CS")
    oid = _order(_sd(direct=1))
    res = client.get(URL.format(oid))
    data = res.get_json()["data"]
    assert data["layout"] == "factory" and data["persisted"] is False
    assert [g["factory"] for g in data["groups"]] == [1, 2] and data["can_check"] == [1, 2]
    labels = [(i["factory"], i["label"]) for i in data["items"]]
    assert labels == [(1, "도면 1 붙박이장"), (1, "도면 2 붙박이장"), (1, "도면 3 붙박이장"), (1, "도면 6 현장사진1.pdf"),
                      (1, "철물 · 기타"), (2, "도면 4 화장대"), (2, "도면 5 화장대"), (2, "철물 · 기타")]
    assert _keys(data, 1, "hardware") == ["hardware:1"] and _keys(data, 2, "hardware") == ["hardware:2"]
    assert _keys(data, 1, "sheet")[0].startswith("sheet:o") and _keys(data, 1, "sheet")[-1].startswith("file:orders/x/up/")
    assert [(g["checked"], g["total"], g["loaded"]) for g in data["groups"]] == [(0, 5, None), (0, 3, None)]


def test_plain_order_keeps_today_list_and_payload_keys(client):
    """1공장뿐 — 지금 목록(제품마다 3줄), 응답 칸도 지금 그대로(공장 칸 없음) + 2026-11-25 can_check(체크할 수 있는 공장들) 하나."""
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd(f2=()))
    data = client.get(URL.format(oid)).get_json()["data"]
    assert set(data) == {"items", "checked_count", "issues_count", "total", "persisted", "departed_at", "departed_by_name",
                         "can_check"}
    assert [i["key"] for i in data["items"]][:3] == ["item0_body", "item0_door", "item0_hardware"]
    assert data["can_check"] == [1]
    saved = client.post(URL.format(oid), json={"updates": [{"key": "item0_body", "checked": True}]}).get_json()["data"]
    assert saved["can_check"] == [1] and saved["checked_count"] == 1  # 저장 응답도 같은 칸


@pytest.mark.parametrize("who,can_check,post_status", [
    ({"role": "ADMIN", "team": "CS"}, [1], 200),
    ({"team": "CONSTRUCTION"}, [1], 200),
    ({"team": "PRODUCTION", "parts": ["cut"]}, [1], 200),  # 1공장 파트 계정
    ({"role": "MANAGER", "team": "PRODUCTION", "lead": True}, [1], 200),  # 1공장 반장 매니저
    ({"team": "PRODUCTION", "parts": ["edge"], "factory": 2}, [], 403),  # 2공장 생산 계정 = 옛 꼴은 보기만
    ({"team": "SHIPMENT"}, [], 403),  # 보기만(출고 · CS · 영업)
    ({"role": "MANAGER", "team": "SHIPMENT"}, [], 403),
    ({"team": "CS"}, [], 403),
    ({"team": "SALES"}, [], 403),
    ({"role": "VIEWER", "team": "SHIPMENT"}, [], 403),
    ({"role": "MANAGER", "team": "DRAWING"}, [], 403),  # 매니저(팀 무관) = 보기만
    ({"role": "MANAGER", "team": None}, [], 403),
    ({"role": "MANAGER", "team": "PRODUCTION"}, [], 403),  # 파트도 반장도 아닌 생산팀 매니저
])
def test_plain_order_can_check_matches_save_gate(client, who, can_check, post_status):
    """옛 꼴 GET can_check = 저장 문 판정 — 빈 목록이면 화면이 보기만 꼴(체크칸 꺼짐 · 누락 신고 · 줄 더하기 없음 · 출발 보고 꺼짐)."""
    _user(client, **who)
    oid = _order(_sd(f2=()))
    res = client.get(URL.format(oid))
    assert res.status_code == 200 and res.get_json()["data"]["can_check"] == can_check
    saved = client.post(URL.format(oid), json={"updates": [{"key": "item0_body", "checked": True}]})
    assert saved.status_code == post_status, saved.get_json()
    if post_status == 403:
        assert "packing" not in (_fresh(oid).get("shipment") or {})


def test_production_manager_writes_only_as_part_or_lead(client):
    """생산팀 매니저 — 파트 계정 · 반장일 때만 자기 공장 줄(사장님 규칙, 역할과 무관). 둘 다 아니면 쓰기 403 · 목록은 매니저라 보기만."""
    oid = _order(_sd())
    _user(client, role="MANAGER", team="PRODUCTION")
    seen = client.get(URL.format(oid))
    assert seen.status_code == 200 and seen.get_json()["data"]["can_check"] == []
    assert client.post(URL.format(oid), json={"updates": [{"key": "hardware:1", "checked": True}]}).status_code == 403
    _user(client, role="MANAGER", team="PRODUCTION", parts=["edge"], factory=2)
    data = client.get(URL.format(oid)).get_json()["data"]
    assert data["can_check"] == [2] and [g["can_check"] for g in data["groups"]] == [False, True]
    assert _check(client, oid, _keys(data, 2)[:1]).status_code == 200
    refused = _check(client, oid, _keys(data, 1)[:1])
    assert refused.status_code == 403 and refused.get_json()["data"]["code"] == "PACKING_FACTORY_FORBIDDEN"
    _user(client, role="MANAGER", team="PRODUCTION", lead=True)
    assert _check(client, oid, _keys(data, 1)[:1]).status_code == 200


# --------------------------------------------------------------------------- #
# 공장마다 상차 완료 → 출발 보고 자동
# --------------------------------------------------------------------------- #
def test_two_factory_loads_then_departed_automatically(client):
    _user(client, team="CONSTRUCTION", name="김시공")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    f1, f2 = _keys(data, 1), _keys(data, 2)
    early = client.post(URL.format(oid), json={"loaded": 1})
    assert early.status_code == 400 and early.get_json()["data"]["code"] == "PACKING_FACTORY_NOT_READY"
    assert early.get_json()["error"] == "1공장 줄을 모두 체크해야 상차 완료할 수 있어요."
    assert _check(client, oid, f1).status_code == 200
    one = client.post(URL.format(oid), json={"loaded": 1}).get_json()["data"]
    assert one["groups"][0]["loaded"]["by_name"] == "김시공" and one["groups"][1]["loaded"] is None
    assert one["departed_at"] is None  # 한 공장만 — 출발 보고 아님
    _check(client, oid, f2)
    two = client.post(URL.format(oid), json={"loaded": 2}).get_json()["data"]
    assert two["departed_at"] and two["departed_by_name"] == "김시공"
    events = [e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id)]
    assert events.count("PACKING_FACTORY_LOADED") == 1 and events[-1] == "PACKING_DEPARTED"
    sd = _fresh(oid)
    packing = sd["shipment"]["packing"]
    assert packing["layout"] == "factory" and set(packing["factory_loaded"]) == {"1", "2"}
    assert packing["factory_loaded"]["1"]["keys"] == f1
    # departed_at 을 읽는 시공 태블릿 '출고' 칸이 그대로 돈다
    assert _packing_fields(sd) == (f"출발 {format_datetime_kst(packing['departed_at'], '%H:%M')}", "departed")  # 한국 시각


def _add_sheet(oid: int, key: str = "orders/x/new.png") -> None:
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd["drawing_current_files"] = sd["drawing_current_files"] + [{"key": key, "filename": "새도면.png"}]
    o.structured_data = sd
    db_session.commit()


def _events(oid: int, kind: str) -> int:
    return db_session.query(OrderEvent).filter_by(order_id=oid, event_type=kind).count()


def test_uncheck_before_departure_reopens_factory_and_blocks_auto_depart(client):
    """출발 전: 상차 완료한 공장 줄 체크를 풀면 그 공장 상차 완료가 풀린다 — 2공장이 상차 완료해도 출발 보고가 안 찍힌다(안 실린 줄)."""
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    f1, f2 = _keys(data, 1), _keys(data, 2)
    _check(client, oid, f1)
    client.post(URL.format(oid), json={"loaded": 1})
    after = _check(client, oid, f1[:1], on=False).get_json()["data"]
    assert after["groups"][0]["loaded"] is None and after["groups"][0]["checked"] == 3
    assert "1" in _fresh(oid)["shipment"]["packing"]["factory_loaded"]  # 읽기는 저장값을 안 고친다(기록은 남음)
    _check(client, oid, f2)
    two = client.post(URL.format(oid), json={"loaded": 2}).get_json()["data"]
    assert two["groups"][1]["loaded"] is not None and two["departed_at"] is None
    early = client.post(URL.format(oid), json={"loaded": 1})
    assert early.status_code == 400 and early.get_json()["data"]["code"] == "PACKING_FACTORY_NOT_READY"
    rechecked = _check(client, oid, f1[:1]).get_json()["data"]
    assert rechecked["groups"][0]["loaded"] is None  # 다시 체크만으로는 안 살아남 — 다시 눌러야 함
    done = client.post(URL.format(oid), json={"loaded": 1}).get_json()["data"]
    assert done["departed_at"]
    assert _events(oid, "PACKING_FACTORY_LOADED") == 2 and _events(oid, "PACKING_DEPARTED") == 1
    # 새 장이 오는 것도(출발 전이면) 그 공장을 풀었다 — 출발 뒤인 지금은 아래 시험
    oid2 = _order(_sd())
    k1 = _keys(client.get(URL.format(oid2)).get_json()["data"], 1)
    _check(client, oid2, k1)
    client.post(URL.format(oid2), json={"loaded": 1})
    _add_sheet(oid2)
    again = client.get(URL.format(oid2)).get_json()["data"]
    assert again["groups"][0]["loaded"] is None and again["groups"][0]["total"] == 5


def test_after_departure_records_stay(client):
    """출발 뒤: 체크 풀기 · 새 장 · 더한 줄로 상차 완료가 다시 안 풀린다(단추가 다시 안 켜짐), departed_at 그대로."""
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    _check(client, oid, _keys(data, 1) + _keys(data, 2))
    client.post(URL.format(oid), json={"loaded": 1})
    gone = client.post(URL.format(oid), json={"loaded": 2}).get_json()["data"]
    _check(client, oid, _keys(data, 1)[:2], on=False)
    client.post(URL.format(oid), json={"add": {"label": "상판 유리", "factory": 2}})
    _add_sheet(oid)
    now = client.get(URL.format(oid)).get_json()["data"]
    assert [g["loaded"] for g in now["groups"]] == [g["loaded"] for g in gone["groups"]] and all(now["groups"][i]["loaded"] for i in (0, 1))
    assert (now["departed_at"], now["departed_by_name"]) == (gone["departed_at"], gone["departed_by_name"])
    assert now["groups"][0]["checked"] < now["groups"][0]["total"]  # 새 줄 · 푼 줄은 미체크로 보이기만


def test_loaded_twice_changes_nothing(client):
    """이미 산 상차 완료를 다시 보냄 → 성공, 시각 · 이름 · 열쇠 · 이벤트 · 버전 그대로(쓰기 0)."""
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    _check(client, oid, _keys(data, 1))
    first = client.post(URL.format(oid), json={"loaded": 1}).get_json()["data"]
    before = _fresh(oid)
    version = db_session.get(Order, oid).mutation_version
    again = client.post(URL.format(oid), json={"loaded": 1})
    assert again.status_code == 200 and again.get_json()["data"]["mutation_receipt"] is None
    assert again.get_json()["data"]["groups"][0]["loaded"] == first["groups"][0]["loaded"]
    assert _fresh(oid) == before and db_session.get(Order, oid).mutation_version == version
    assert _events(oid, "PACKING_FACTORY_LOADED") == 1


def test_departed_again_on_factory_layout_changes_nothing(client):
    """공장 꼴 출발 뒤 [상차 완료 → 출발 보고](옛 단추) 다시 — 2공장 생산 계정이어도 성공, departed_at · 이름 그대로 · 이벤트 없음."""
    _user(client, team="CONSTRUCTION", name="박출고")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    _check(client, oid, _keys(data, 1) + _keys(data, 2))
    gone = client.post(URL.format(oid), json={"departed": True}).get_json()["data"]
    for who in ({"team": "CONSTRUCTION"}, {"team": "PRODUCTION", "lead": True, "factory": 2}):
        _user(client, **who)
        res = client.post(URL.format(oid), json={"departed": True})
        assert res.status_code == 200, res.get_json()
        assert (res.get_json()["data"]["departed_at"], res.get_json()["data"]["departed_by_name"]) == (gone["departed_at"], "박출고")
    assert _events(oid, "PACKING_DEPARTED") == 1


def test_departed_in_old_layout_then_second_factory_shows_unloaded_groups(client):
    """옛 꼴로 출발한 뒤 2공장 장이 생긴 주문(공장 기록 없음) — 지금 동작 그대로: 머리 '출발 보고됨', 두 공장 상차 완료 없음(줄은 새로 미체크),
    줄을 모두 체크하면 [N공장 상차 완료]를 누를 수 있고 기록만 남는다(출발 시각은 그대로)."""
    old = [{"key": f"item0_{x}", "label": x, "qty": 1, "checked": True, "by_name": "박출고"} for x in ("body", "door", "hardware")]
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd(packing={"items": old, "departed_at": "2026-11-24T00:10:00+00:00", "departed_by_name": "박출고"}))
    data = client.get(URL.format(oid)).get_json()["data"]
    assert data["departed_at"] and [g["loaded"] for g in data["groups"]] == [None, None] and data["checked_count"] == 0
    assert data["legacy_count"] == 0  # 출발 뒤라 '다시 체크' 안내 없음
    _check(client, oid, _keys(data, 1))
    one = client.post(URL.format(oid), json={"loaded": 1}).get_json()["data"]
    assert one["groups"][0]["loaded"] is not None and one["departed_at"] == "2026-11-24T00:10:00+00:00"


def test_old_depart_button_on_mixed_order_needs_all_and_loads_remaining(client):
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    _check(client, oid, _keys(data, 1))
    half = client.post(URL.format(oid), json={"departed": True})
    assert half.status_code == 400 and half.get_json()["error"] == "전 항목 체크 후 출발 보고"
    _check(client, oid, _keys(data, 2))
    done = client.post(URL.format(oid), json={"departed": True}).get_json()["data"]
    assert done["departed_at"] and all(g["loaded"] for g in done["groups"])


# --------------------------------------------------------------------------- #
# 권한 — 생산팀은 자기 공장 줄만
# --------------------------------------------------------------------------- #
def test_factory2_lead_checks_only_own_factory(client):
    _user(client, team="PRODUCTION", name="강반장", lead=True, factory=2)
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    assert data["can_check"] == [2] and [g["can_check"] for g in data["groups"]] == [False, True]
    before = _fresh(oid)
    res = _check(client, oid, _keys(data, 1)[:1])
    assert res.status_code == 403 and res.get_json()["data"]["code"] == "PACKING_FACTORY_FORBIDDEN"
    assert res.get_json()["error"] == "1공장 줄은 1공장에서 체크해요. 내 공장(2공장) 줄만 체크할 수 있어요."
    assert _fresh(oid) == before  # 쓰기 0
    assert client.post(URL.format(oid), json={"loaded": 1}).status_code == 403
    assert _check(client, oid, _keys(data, 2)).status_code == 200
    loaded = client.post(URL.format(oid), json={"loaded": 2}).get_json()["data"]
    assert loaded["groups"][1]["loaded"]["by_name"] == "강반장" and loaded["departed_at"] is None
    # 더하기는 자기 공장으로(고르기 없음)
    added = client.post(URL.format(oid), json={"add": {"label": "상판 유리", "qty": 2}}).get_json()["data"]
    assert [i["factory"] for i in added["items"] if i["label"] == "상판 유리"] == [2]


def test_factory1_part_account_writes_plain_order_factory2_cannot(client):
    """1공장뿐인 주문 = 모든 줄이 1공장 몫 — 1공장 파트 계정은 체크(새 권한), 2공장 계정은 403."""
    oid = _order(_sd(f2=()))
    _user(client, team="PRODUCTION", parts=["cut"])
    assert _check(client, oid, ["item0_body"]).status_code == 200
    _user(client, team="PRODUCTION", parts=["cut"], factory=2)
    res = _check(client, oid, ["item0_door"])
    assert res.status_code == 403 and res.get_json()["data"]["code"] == "PACKING_FACTORY_FORBIDDEN"


def test_admin_add_needs_factory_choice_on_mixed_order(client):
    _user(client, role="ADMIN", team="CS")
    oid = _order(_sd())
    res = client.post(URL.format(oid), json={"add": {"label": "경첩"}})
    assert res.status_code == 400 and res.get_json()["data"]["code"] == "PACKING_FACTORY_REQUIRED"
    ok = client.post(URL.format(oid), json={"add": {"label": "경첩", "factory": 2}}).get_json()["data"]
    assert [(i["factory"], i["kind"]) for i in ok["items"] if i["label"] == "경첩"] == [(2, "custom")]
    assert client.post(URL.format(oid), json={"loaded": 3}).status_code == 400


def test_loaded_on_plain_order_is_refused(client):
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd(f2=()))
    res = client.post(URL.format(oid), json={"loaded": 1})
    assert res.status_code == 400 and "packing" not in (_fresh(oid).get("shipment") or {})


@pytest.mark.parametrize("role,team,status", [
    ("MANAGER", "PRODUCTION", 200),  # 매니저는 팀과 상관없이 목록 보기만(p3k — 바로 앞 판 403)
    ("MANAGER", "DRAWING", 200),  # 운영(3단계 전): POST 됨 · GET 403 → 2026-11-25 부터 쓰기 닫고 보기 엶
    ("MANAGER", None, 200),
    ("VIEWER", "DRAWING", 403),  # 도면 · 생산 · 팀 없는 조회 전용은 예전처럼 못 봄
    ("VIEWER", None, 403),
    ("VIEWER", "SHIPMENT", 200),  # 예전 읽기 문 그대로(조회 전용)
    ("STAFF", "SHIPMENT", 200),  # 2026-11-25 부터 보기만 — 목록은 그대로
    ("MANAGER", "SHIPMENT", 200),
    ("STAFF", "CS", 200),
    ("STAFF", "ACCOUNTING", 200),
    ("STAFF", "SALES", 200),
    ("STAFF", "PRODUCTION", 403),  # 파트도 반장도 아닌 생산팀(보기만)
    ("VIEWER", "PRODUCTION", 403),
])
def test_get_gate_matches_write_policy(client, role, team, status):
    _user(client, role=role, team=team)
    assert client.get(URL.format(_order(_sd()))).status_code == status


@pytest.mark.parametrize("team", ["DRAWING", None, "PRODUCTION"])
def test_any_team_manager_sees_factory_layout_view_only(client, team):
    """매니저 × (도면 · 팀 없음 · 생산 파트 없음) — 공장 꼴도 GET 200 · can_check 빈 목록(묶음마다 거짓) · 줄 체크 · 상차 완료 403."""
    _user(client, role="MANAGER", team=team)
    oid = _order(_sd())
    res = client.get(URL.format(oid))
    assert res.status_code == 200, res.get_json()
    data = res.get_json()["data"]
    assert data["can_check"] == [] and [g["can_check"] for g in data["groups"]] == [False, False]
    assert _check(client, oid, _keys(data, 1)[:1]).status_code == 403
    assert client.post(URL.format(oid), json={"loaded": 1}).status_code == 403
    assert "packing" not in (_fresh(oid).get("shipment") or {})


# --------------------------------------------------------------------------- #
# 바뀌는 경우 — 기록을 조용히 잃지 않는다
# --------------------------------------------------------------------------- #
def test_legacy_checks_get_notice_and_stay_stored(client):
    """옛 꼴(제품 3줄)로 2줄 체크한 주문에 2공장 장이 생김 → 공장 꼴 + "다시 체크" 안내, 옛 줄은 지우지 않는다."""
    legacy = [{"key": f"item0_{s}", "label": f"붙박이장 {s}", "qty": 1, "checked": s != "hardware", "at": None,
               "by_name": "박출고", "issue": None} for s in ("body", "door", "hardware")]
    legacy.append({"key": "custom_1_3", "label": "상판 유리", "qty": 1, "checked": True, "at": None, "by_name": "박출고",
                   "issue": None})
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd(packing={"items": legacy, "updated_at": None}))
    data = client.get(URL.format(oid)).get_json()["data"]
    assert data["layout"] == "factory" and data["legacy_count"] == 2
    assert not [i for i in data["items"] if i["key"].startswith("item0_")]
    assert [(i["factory"], i["checked"]) for i in data["items"] if i["key"] == "custom_1_3"] == [(1, True)]  # 더한 줄은 1공장으로 살아남음
    _check(client, oid, _keys(data, 2)[:1])
    stored = {r["key"]: r for r in _fresh(oid)["shipment"]["packing"]["items"]}
    assert stored["item0_body"]["checked"] is True and stored["item0_door"]["checked"] is True  # 기록 그대로


def test_back_to_one_factory_keeps_factory_layout_and_checks(client):
    """섞인 주문이 다시 1공장만 됨 → 공장 꼴로 저장했으면 그대로(1공장 묶음 하나), 옮겨 온 장의 체크도 따라온다."""
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    moved = _keys(data, 2, "sheet")[0]
    _check(client, oid, [moved])
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd["drawing_factory"] = {"sheets": {}, "files": {}}
    o.structured_data = sd
    db_session.commit()
    back = client.get(URL.format(oid)).get_json()["data"]
    assert back["layout"] == "factory" and [g["factory"] for g in back["groups"]] == [1]
    assert [i["checked"] for i in back["items"] if i["key"] == moved] == [True]
    assert pf.packing_glance(_fresh(oid))["text"] == "1/6"


def test_sheet_removed_hides_line_but_keeps_state_and_load(client):
    _user(client, team="CONSTRUCTION")
    oid = _order(_sd())
    data = client.get(URL.format(oid)).get_json()["data"]
    _check(client, oid, _keys(data, 2))
    client.post(URL.format(oid), json={"loaded": 2})
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd["drawing_current_files"] = sd["drawing_current_files"][:4]  # 2공장 장 하나 빠짐(품목 취소 등)
    o.structured_data = sd
    db_session.commit()
    after = client.get(URL.format(oid)).get_json()["data"]
    assert after["groups"][1]["total"] == 2 and after["groups"][1]["loaded"] is not None  # 빠짐은 상차 완료를 안 깸


def test_glance_texts():
    assert pf.packing_glance({"items": []}) is None
    sd = _sd()
    assert pf.packing_glance(sd) == {"text": "1공장 0/4 · 2공장 0/3", "present": False, "departed": False, "groups": 2}


@pytest.mark.parametrize("extra,status", [({"parts": ["cut"]}, 200), ({"lead": True}, 200), ({}, 403)])
def test_auth_guard_lets_production_writers_through(client, app, extra, status):
    """AUTH-01 앞문(정책 PACKING_WRITE 문지기)도 같은 함수 — 파트 계정 · 반장 통과, 보기만 생산팀은 앞문 403."""
    sentinel = object()
    prev = app.config.get("AUTH_POLICY_ENABLED", sentinel)
    app.config["AUTH_POLICY_ENABLED"] = True
    try:
        _user(client, team="PRODUCTION", **extra)
        res = _check(client, _order(_sd()), ["hardware:1"])
        assert res.status_code == status, res.get_data(as_text=True)
        assert res.headers.get("X-Auth-Policy") == (None if status == 200 else "denied")
    finally:
        if prev is sentinel:
            app.config.pop("AUTH_POLICY_ENABLED", None)
        else:
            app.config["AUTH_POLICY_ENABLED"] = prev


# --------------------------------------------------------------------------- #
# 옛 코드와 새 코드(foms/areas/packing)가 같은 요청에 같은 답을 하고 같은 문서를 남기는지
# --------------------------------------------------------------------------- #
_STAMP = re.compile(r"\d{4}-\d\d-\d\dT[\d:.]+(\+00:00)?|custom_\d+")
_ALL = "모두"
_LIST = [{"updates": [{"key": "item0_body", "checked": True}, {"key": "없는 줄", "checked": True}, "글자"]},
         {"updates": [{"key": "item0_door", "issue": "damaged"}]}, {"updates": [{"key": "item0_door", "issue": ""}]},
         {"add": {"label": " 유리 ", "qty": "3"}}, {"add": {"label": "나사", "qty": -2}}, {"add": {"label": "피스", "qty": "여럿"}},
         {"departed": True}, {"updates": _ALL, "departed": True}, {"departed": True}, {"loaded": 1}]
_FACTORY = [{"updates": [{"key": "hardware:1", "checked": True}]}, {"updates": [{"key": "hardware:2", "issue": "short"}]},
            {"add": {"label": "유리", "factory": 2}}, {"add": {"label": "유리"}}, {"loaded": 1}, {"departed": True},
            {"updates": _ALL, "loaded": 1}, {"loaded": 1}, {"loaded": 2}, {"departed": True},
            {"updates": [{"key": "hardware:1", "checked": False}]}]
_WRONG = [{}, {"updates": "글자"}, {"add": []}, {"add": {"label": " "}}, {"loaded": 3}, {"updates": [{"key": "x", "issue": "분실"}]}]


def _play(client, sd: dict, bodies: list[dict]) -> list:
    """요청을 차례로 보내고 답과, 그때마다 남은 문서와 사건을 모은다. 시각과 새 줄 번호는 가린다."""
    oid = _order(copy.deepcopy(sd))
    seen = []
    for body in bodies:
        if body.get("updates") == _ALL:
            rows = client.get(URL.format(oid)).get_json().get("data", {}).get("items", [])
            body = {**body, "updates": [{"key": row["key"], "checked": True} for row in rows]}
        for answer in (client.post(URL.format(oid), json=body), client.get(URL.format(oid)),
                       client.get(URL.format(oid) + f"?date={get_today_kst().isoformat()}")):
            data = answer.get_json()
            if isinstance(data.get("data"), dict):
                data["data"].pop("mutation_receipt", None)
            seen.append([answer.status_code, data])
        seen.append(_fresh(oid))
    events = db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id)
    seen.append([[event.event_type, event.payload] for event in events])
    return json.loads(_STAMP.sub("때", json.dumps(seen, ensure_ascii=False, sort_keys=True)))


@pytest.mark.parametrize("who", [{"role": "ADMIN", "team": "CS"}, {"team": "PRODUCTION", "parts": ["cut"]},
                                 {"team": "PRODUCTION", "parts": ["edge"], "factory": 2}, {"team": "SHIPMENT"}, {"team": "DRAWING"}])
@pytest.mark.parametrize("f2,bodies", [((), _LIST + _WRONG), ((3, 4), _FACTORY + _WRONG)])
def test_new_code_answers_and_stores_the_same(client, monkeypatch, who, f2, bodies):
    _user(client, **who)
    sd, results = _sd(f2=f2, direct=1), []
    for get_view, save_view in ((old.api_shipment_packing_get, old.api_shipment_packing_save),
                                (new.packing_get, new.packing_save)):
        monkeypatch.setitem(client.application.view_functions, "erp_shipment.api_shipment_packing_get", get_view)
        monkeypatch.setitem(client.application.view_functions, "erp_shipment.api_shipment_packing_save", save_view)
        results.append(_play(client, sd, bodies))
    assert results[0] == results[1]
    assert 500 not in [step[0] for step in results[0] if isinstance(step, list) and step]
