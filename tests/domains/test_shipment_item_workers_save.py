"""제품별 시공자 — 저장 API(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §5.3 · §11 save).

같은 길 ``POST /api/erp/shipment/update/<id>`` 에 ``item_workers = {참조: [이름]}`` 가 온다:
체크한 품목 여럿 = 요청 한 번 · 판 번호 한 번 · 감사 묶음 하나, 받은 품목만 바뀐다, 주문 칸과 같이 오면 400,
한 품목에 우리 + 외주 422(§2.3-8), 합쳐서 10명 넘으면 422, 낡은 판 번호 409, 시공팀 · 영업팀 403, 원장 ``items.<n>.workers``,
저장 뒤 출고 캐시 비우기, 어제 표시(``separate_items``)는 옮겨 담기고 지워진다. 견본 이름은 지어낸 것.
"""
from __future__ import annotations

import datetime
import itertools

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.api.shipment import settings as settings_api
from foms.services.audit_message_display import path_label
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.writer import ALLOWED_SETTINGS_KEYS
from models import Order, OrderFieldChange, OrderScheduleDate, SecurityLog, SystemSetting, User

_seq = itertools.count(1)
U1, U2, U3 = (f"00000000-0000-4000-8000-0000000001{n}0" for n in (1, 2, 3))
SETTINGS = {
    "construction_workers": [{"name": "가짜박성호", "capacity": 30, "off_dates": []},
                             {"name": "가짜최동욱", "capacity": 30, "off_dates": []}],
    "separate_installers": [{"name": "가짜행거외주", "kind": "outsource"}],
}


@pytest.fixture(autouse=True)
def _reset_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _item(width: str, uid: str | None = None) -> dict:
    it = {"product_name": f"가짜장{width}", "spec_width": width, "quantity": 1}
    if uid:
        it["uid"] = uid
    return it


def _order(workers: list[str] | None = None, items: list[dict] | None = None, **shipment) -> int:
    """품목 셋(14.7 · 8.5 · 3.0자) 주문 — 시공일 내일."""
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": "가짜한서윤", "phone": "010-0000-0000"}},
        "workflow": {"stage": "CONSTRUCTION"},
        "items": items if items is not None else [_item("4410", U1), _item("2550", U2), _item("900", U3)],
        "schedule": {"construction": {"date": _d(1), "time": "오전"}},
        "shipment": {"construction_workers": workers if workers is not None else ["가짜박성호"], **shipment},
    }
    order = Order(received_date=_d(), customer_name="가짜한서윤", phone="010-0000-0000", address="가짜시 가짜구 1",
                  product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="CONSTRUCTION")
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=_d(1), source="beta_schedule"))
    db_session.commit()
    return order.id


def _login(client, *, role: str = "STAFF", team: str = "CS") -> User:
    n = next(_seq)
    user = User(username=f"itemworkers_{n}", password=generate_password_hash("x"), role=role, team=team,
                name=f"가짜직원{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _save(client, oid: int, body: dict):
    return client.post(f"/api/erp/shipment/update/{oid}", json=body, headers={"X-Requested-With": "XMLHttpRequest"})


def _shipment(oid: int) -> dict:
    db_session.expire_all()
    return db_session.get(Order, oid).structured_data.get("shipment") or {}


def _workers(oid: int) -> tuple:
    """(합친 목록, 품목 칸) — 시공자 두 칸만 본다."""
    shipment = _shipment(oid)
    return shipment.get("construction_workers"), shipment.get("item_workers")


def test_checked_items_save_in_one_request_and_only_received_items_change(app, client) -> None:
    """12-04 추가 말씀 — 체크한 품목 여럿 = 요청 한 번 · 판 번호 한 번 · 감사 묶음 하나."""
    oid = _order()
    _login(client)
    before = db_session.get(Order, oid).mutation_version
    res = _save(client, oid, {"item_workers": {U2: ["가짜최동욱"], U3: ["가짜최동욱"]}, "settings_version": before})
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()["data"]
    assert data["version"] == before + 1
    assert data["item_workers"] == {U1: ["가짜박성호"], U2: ["가짜최동욱"], U3: ["가짜최동욱"]}
    assert data["construction_workers"] == ["가짜박성호", "가짜최동욱"]
    shipment = _shipment(oid)
    assert shipment["item_workers"] == {U1: ["가짜박성호"], U2: ["가짜최동욱"], U3: ["가짜최동욱"]}
    assert shipment["construction_workers"] == ["가짜박성호", "가짜최동욱"]  # 품목 차례로 합친 목록(서버가 다시 만든다)
    logs = db_session.query(SecurityLog).filter(SecurityLog.action == "SHIPMENT_UPDATED").all()
    assert len(logs) == 1 and logs[0].detail["fields"] == ["item_workers", "settings_version"]
    assert "item_workers" in ALLOWED_SETTINGS_KEYS


def test_ledger_rows_for_item_workers_and_order_list(app, client) -> None:
    """감사 — 품목 줄 '시공자'(``items.<n>.workers`` · 품목 이름 · uid)와 합친 목록이 바뀌면 시공 인원 줄도."""
    oid = _order()
    _login(client)
    assert _save(client, oid, {"item_workers": {U2: ["가짜행거외주"]}}).status_code == 200
    db_session.expire_all()
    rows = {r.path: r for r in db_session.query(OrderFieldChange).filter(OrderFieldChange.order_id == oid)}
    assert set(rows) == {"items.1.workers", "shipment.construction_workers"}
    assert rows["items.1.workers"].path_template == "items.*.workers"
    assert (rows["items.1.workers"].before_value, rows["items.1.workers"].after_value) == ('["가짜박성호"]', '["가짜행거외주"]')
    assert path_label("items.1.workers") == "2번 품목 시공자"  # 감사 화면 글


def test_both_keys_400_and_mixed_item_422_change_nothing(app, client) -> None:
    oid = _order()
    _login(client)
    version = db_session.get(Order, oid).mutation_version
    both = _save(client, oid, {"item_workers": {U1: ["가짜최동욱"]}, "construction_workers": ["가짜최동욱"]})
    assert both.status_code == 400 and both.get_json() == {
        "success": False, "data": None, "error": "품목 시공자와 주문 시공자를 같이 보낼 수 없어요",
        "message": "품목 시공자와 주문 시공자를 같이 보낼 수 없어요", "code": "ITEM_WORKERS_WITH_ORDER_WORKERS"}
    mixed = _save(client, oid, {"item_workers": {U1: ["가짜최동욱"], U2: ["가짜박성호", "가짜행거외주"]}})
    assert mixed.status_code == 422
    assert mixed.get_json()["error"] == "한 품목에 우리 시공자와 외주 · 협력사를 같이 넣을 수 없어요"
    assert _workers(oid) == (["가짜박성호"], None)
    assert db_session.get(Order, oid).mutation_version == version


def test_more_than_ten_names_in_total_is_422_and_rolled_back(app, client) -> None:
    oid = _order()
    _login(client)
    six = [f"가짜일꾼{i}" for i in range(6)]
    five = [f"가짜도움{i}" for i in range(5)]
    res = _save(client, oid, {"item_workers": {U1: six, U2: five}})
    assert res.status_code == 422 and res.get_json()["error"] == "한 주문에 시공자는 10명까지예요"
    assert _workers(oid) == (["가짜박성호"], None)
    # 대조군 — 셋째 품목(요청에 없음)의 가짜박성호까지 합쳐 10명은 된다
    assert _save(client, oid, {"item_workers": {U1: six, U2: five[:3]}}).status_code == 200
    assert len(_workers(oid)[0]) == 10


def test_stale_version_409_keeps_items(app, client) -> None:
    oid = _order()
    _login(client, team="SHIPMENT")
    res = _save(client, oid, {"item_workers": {U1: ["가짜최동욱"]}, "settings_version": 999})
    assert res.status_code == 409 and res.get_json()["success"] is False
    assert _workers(oid) == (["가짜박성호"], None)


@pytest.mark.parametrize("team", ["SALES", "CONSTRUCTION"])
def test_sales_and_construction_teams_403(app, client, team) -> None:
    oid = _order()
    _login(client, team=team)
    assert _save(client, oid, {"item_workers": {U1: ["가짜최동욱"]}}).status_code == 403
    assert "item_workers" not in _shipment(oid)


def test_save_clears_shipment_cache(app, client, monkeypatch) -> None:
    """저장 뒤 출고 캐시 묶음 비우기 조건에 품목 칸(안 하면 날짜 숫자 · 남은 자수가 최대 300초 늦다)."""
    calls: list[int] = []
    monkeypatch.setattr(settings_api, "_invalidate_shipment_after_workers", lambda order: calls.append(order.id))
    oid = _order()
    _login(client)
    assert _save(client, oid, {"item_workers": {U1: ["가짜최동욱"]}}).status_code == 200
    assert _save(client, oid, {"construction_time": "오후"}).status_code == 200  # 대조군 — 시공 시간만은 안 비운다
    assert calls == [oid]


def test_yesterday_marks_are_moved_into_items_and_dropped(app, client) -> None:
    oid = _order(["가짜박성호", "가짜행거외주"], separate_items=[U2])
    _login(client)
    assert _save(client, oid, {"item_workers": {U3: ["가짜최동욱"]}}).status_code == 200
    shipment = _shipment(oid)
    assert shipment["item_workers"] == {U1: ["가짜박성호"], U2: ["가짜행거외주"], U3: ["가짜최동욱"]}
    assert "separate_items" not in shipment


def test_old_items_without_uid_are_addressed_by_position(app, client) -> None:
    oid = _order(items=[_item("4410"), _item("2550")])
    _login(client)
    res = _save(client, oid, {"item_workers": {"idx:1": ["가짜최동욱"], "idx:9": ["가짜"]}})
    assert res.status_code == 200
    db_session.expire_all()
    items = db_session.get(Order, oid).structured_data["items"]
    assert all(len(it.get("uid") or "") == 36 for it in items)
    assert _shipment(oid)["item_workers"] == {items[0]["uid"]: ["가짜박성호"], items[1]["uid"]: ["가짜최동욱"]}


def test_order_list_save_on_split_order_uses_safety_rule(app, client) -> None:
    """AS 줄 칸 · 옛 목록 칸 · 폰 편집 — 나눈 주문에 주문 목록이 오면 같으면 그대로, 다르면 안전 규칙(§5.4)."""
    oid = _order(["가짜박성호", "가짜최동욱"], item_workers={U1: ["가짜박성호"], U2: ["가짜최동욱"], U3: []})
    _login(client)
    same = _save(client, oid, {"construction_workers": ["가짜최동욱", "가짜박성호"]})
    assert same.status_code == 200 and same.get_json()["data"]["item_workers"][U3] == []
    assert _shipment(oid)["item_workers"] == {U1: ["가짜박성호"], U2: ["가짜최동욱"], U3: []}
    assert _save(client, oid, {"construction_workers": ["가짜박성호", "가짜행거외주"]}).status_code == 200
    shipment = _shipment(oid)
    assert shipment["item_workers"] == {U1: ["가짜행거외주"], U2: [], U3: []}  # 뺀 이름은 모든 품목에서, 외주는 첫 품목에
    assert shipment["construction_workers"] == ["가짜행거외주"]
