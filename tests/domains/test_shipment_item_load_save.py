"""제품별 상차지 — 저장 API(설계서 2026-12-07 출고 탭 상차지 정하기).

같은 길 ``POST /api/erp/shipment/update/<id>`` 에 ``item_load = {참조: 1|2}`` 가 온다:
시공팀 · 영업팀 403, 낡은 판 번호 409, 같은 Idempotency-Key 다시 보냄은 그대로 돌려주고 알림은 한 번만,
모르는 참조 · 1 · 2 가 아닌 값은 422(아무것도 안 바뀜), 사전이 아니면 400, 응답에 ``item_load`` · ``load_places`` · ``load_notified``.
견본 이름은 지어낸 것.
"""
from __future__ import annotations

import copy
import datetime
import itertools

import pytest
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.notifications import push_sender
from tests.support.ship_assign_paths import ALLOWED_SETTINGS_KEYS
from models import Notification, Order, OrderScheduleDate, SystemSetting, User
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture

_seq = itertools.count(1)
U1, U2, U3 = (f"00000000-0000-4000-8000-0000000002{n}0" for n in (1, 2, 3))
INSTALLER = "가짜박성호"
SETTINGS = {"construction_workers": [{"name": INSTALLER, "capacity": 30, "off_dates": []}], "separate_installers": []}


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _item(width: str, uid: str) -> dict:
    return {"product_name": f"가짜장{width}", "spec_width": width, "quantity": 1, "uid": uid}


def _order(workers: list[str] | None = None) -> int:
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": "가짜한서윤", "phone": "010-0000-0000"}},
        "workflow": {"stage": "CONSTRUCTION"},
        "items": [_item("4410", U1), _item("2550", U2), _item("900", U3)],
        "schedule": {"construction": {"date": _d(1), "time": "오전"}},
        "shipment": {"construction_workers": workers if workers is not None else [INSTALLER]},
    }
    order = Order(received_date=_d(), customer_name="가짜한서윤", phone="010-0000-0000", address="가짜시 가짜구 1",
                  product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="CONSTRUCTION")
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=_d(1), source="beta_schedule"))
    db_session.commit()
    return order.id


def _user(name: str, *, role: str = "STAFF", team: str = "CS") -> User:
    n = next(_seq)
    user = User(username=f"itemload_{n}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, *, team: str = "SHIPMENT") -> User:
    user = _user(f"가짜출고{next(_seq)}", team=team)
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _save(client, oid: int, body: dict, **headers):
    return client.post(f"/api/erp/shipment/update/{oid}", json=body,
                       headers={"X-Requested-With": "XMLHttpRequest", **headers})


def _stored(oid: int) -> dict:
    db_session.expire_all()
    return (db_session.get(Order, oid).structured_data.get("shipment") or {}).get("item_load") or {}


@pytest.fixture(autouse=True)
def _pushes(monkeypatch) -> list[int]:
    """폰 알림 큐는 시험에서 부르지 않고 번호만 센다."""
    calls: list[int] = []
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, db=None: calls.append(nid) or {})
    return calls


def test_save_returns_resolved_load_places_and_notified(app, client, _pushes) -> None:
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    version = db_session.get(Order, oid).mutation_version
    res = _save(client, oid, {"item_load": {U2: 2}, "settings_version": version})
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()["data"]
    assert data["version"] == version + 1
    assert data["item_load"] == {U1: 1, U2: 2, U3: 1}
    assert data["load_places"] == [1, 2]
    assert data["load_notified"] == [INSTALLER]
    assert _stored(oid) == {U2: 2}  # 만든 공장(1)과 다를 때만 적는다
    assert "item_load" in ALLOWED_SETTINGS_KEYS
    assert len(_pushes) == 1


def test_same_value_saves_nothing_and_notifies_nobody(app, client, _pushes) -> None:
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    res = _save(client, oid, {"item_load": {U1: 1}})
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["load_notified"] == [] and data["load_places"] == [1]
    assert _stored(oid) == {}
    assert _pushes == [] and db_session.query(Notification).count() == 0


@pytest.mark.parametrize("team", ["SALES", "CONSTRUCTION"])
def test_sales_and_construction_teams_403(app, client, team) -> None:
    oid = _order()
    _login(client, team=team)
    assert _save(client, oid, {"item_load": {U1: 2}}).status_code == 403
    assert _stored(oid) == {}


def test_stale_version_409_changes_nothing(app, client, _pushes) -> None:
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    res = _save(client, oid, {"item_load": {U1: 2}, "settings_version": 999})
    assert res.status_code == 409 and res.get_json()["success"] is False
    assert _stored(oid) == {} and _pushes == []


def test_same_idempotency_key_replays_without_second_notification(app, client, _pushes) -> None:
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    key = "load-key-0001"
    first = _save(client, oid, {"item_load": {U1: 2}}, **{"Idempotency-Key": key})
    again = _save(client, oid, {"item_load": {U1: 2}}, **{"Idempotency-Key": key})
    assert first.status_code == 200 and again.status_code == 200
    assert first.get_json()["data"]["load_notified"] == [INSTALLER]
    assert again.get_json()["data"]["load_notified"] == []  # 다시 보냄 = 알림 없음
    assert again.get_json()["data"]["item_load"] == {U1: 2, U2: 1, U3: 1}
    assert db_session.query(Notification).count() == 1 and len(_pushes) == 1


@pytest.mark.parametrize("body, code, message", [
    ({U1: 3}, "ITEM_LOAD_INVALID", "상차지는 1공장 · 2공장 · 두 곳 중 하나예요"),
    ({U1: 0}, "ITEM_LOAD_INVALID", "상차지는 1공장 · 2공장 · 두 곳 중 하나예요"),
    ({"idx:99": 2}, "ITEM_LOAD_UNKNOWN_ITEM", "없는 제품이에요. 새로 고친 뒤 다시 골라 주세요"),
    ({"없는참조": 1}, "ITEM_LOAD_UNKNOWN_ITEM", "없는 제품이에요. 새로 고친 뒤 다시 골라 주세요"),
])
def test_unknown_ref_or_bad_value_422_and_rolled_back(app, client, body, code, message) -> None:
    oid = _order()
    _login(client)
    version = db_session.get(Order, oid).mutation_version
    res = _save(client, oid, {"item_load": {U2: 2, **body}})
    assert res.status_code == 422, res.get_data(as_text=True)
    body_json = res.get_json()
    assert body_json["success"] is False and body_json["code"] == code and body_json["message"] == message
    assert _stored(oid) == {}  # 같이 온 U2 도 되감긴다
    assert db_session.get(Order, oid).mutation_version == version


@pytest.mark.parametrize("bad", [[U1], "1", 2, None])
def test_non_dict_item_load_400(app, client, bad) -> None:
    oid = _order()
    _login(client)
    res = _save(client, oid, {"item_load": bad})
    assert res.status_code == 400 and res.get_json()["code"] == "ITEM_LOAD_INVALID"
    assert _stored(oid) == {}


def _order_without_uid() -> int:
    """품목에 uid 가 아직 없는 옛 주문(첫 쓰기가 uid 를 단다)."""
    oid = _order()
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    for item in sd["items"]:
        item.pop("uid")
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return oid


def _uids(oid: int) -> list[str]:
    db_session.expire_all()
    return [item["uid"] for item in db_session.get(Order, oid).structured_data["items"]]


def test_idx_ref_still_works_after_uids_were_minted_by_a_load_save(app, client) -> None:
    """화면이 옛 ``idx:N`` 참조를 쥔 채 두 번째 저장을 보내도 받는다(uid 가 이미 달린 품목) — 알림은 uid 단위."""
    oid = _order_without_uid()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    first = _save(client, oid, {"item_load": {"idx:0": 2}})
    assert first.status_code == 200, first.get_data(as_text=True)
    uids = _uids(oid)
    assert first.get_json()["data"]["item_refs"]["idx:0"] == uids[0]
    second = _save(client, oid, {"item_load": {"idx:1": 2}})  # 아직 idx 로 말하는 화면
    assert second.status_code == 200, second.get_data(as_text=True)
    assert _stored(oid) == {uids[0]: 2, uids[1]: 2}
    assert second.get_json()["data"]["item_load"] == {uids[0]: 2, uids[1]: 2, uids[2]: 1}


def test_idx_and_uid_of_the_same_item_in_one_request_do_not_double_count(app, client) -> None:
    oid = _order_without_uid()
    _login(client)
    _save(client, oid, {"item_load": {"idx:0": 2}})
    uids = _uids(oid)
    res = _save(client, oid, {"item_load": {"idx:0": 1, uids[0]: 2}})  # 같은 품목 — 뒤 값이 이긴다
    assert res.status_code == 200, res.get_data(as_text=True)
    assert _stored(oid) == {uids[0]: 2}


def test_worker_save_after_load_save_accepts_idx_ref(app, client) -> None:
    """반대 순서 — 상차지 저장이 uid 를 단 뒤 옛 ``idx:N`` 으로 온 시공자 저장도 받는다."""
    oid = _order_without_uid()
    _login(client)
    _save(client, oid, {"item_load": {"idx:0": 2}})
    uids = _uids(oid)
    res = _save(client, oid, {"item_workers": {"idx:1": ["가짜최동욱"]}})
    assert res.status_code == 200, res.get_data(as_text=True)
    db_session.expire_all()
    stored = db_session.get(Order, oid).structured_data["shipment"]["item_workers"]
    assert stored[uids[1]] == ["가짜최동욱"] and stored[uids[0]] == [INSTALLER]


def test_load_save_returns_uid_refs_for_uidless_items_notification_uses_them(app, client, _pushes) -> None:
    """uid 없는 옛 품목에 처음 저장하면 알림이 ``idx:N`` 이 아니라 달린 uid 로 합친다(두 번째 저장과 같은 품목)."""
    oid = _order_without_uid()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {"item_load": {"idx:0": 2}})
    uids = _uids(oid)
    res = _save(client, oid, {"item_load": {uids[0]: 1}})  # uid 로 되돌림 — 같은 품목이라 알림이 지워진다
    assert res.status_code == 200
    assert db_session.query(Notification).count() == 0


def test_real_freelancer_is_refused_on_load_save(app, client) -> None:
    """프리랜서(영업팀 계정을 켠 것)는 상차지를 못 바꾼다 — 시공자 고르기 창과 같은 기준."""
    from tests.security.test_freelancer_gate import _freelancer, _link

    oid = _order()
    user = _freelancer()
    _link(oid, user)  # 내 주문이어도 막힌다
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    res = _save(client, oid, {"item_load": {U1: 2}})
    assert res.status_code == 403
    assert _stored(oid) == {}


def test_server_refuses_item_load_for_list_freelancer_even_when_policy_allows(app, client, monkeypatch) -> None:
    """정책 문지기를 지나는 출고 계정이라도 ``is_list_freelancer`` 가 참이면 403 + 전용 code."""
    from tests.support import ship_assign_paths as settings_api

    oid = _order()
    _login(client)
    monkeypatch.setattr(*settings_api.patch_target("is_list_freelancer"), lambda user: True)
    res = _save(client, oid, {"item_load": {U1: 2}})
    assert res.status_code == 403 and res.get_json()["code"] == "ITEM_LOAD_FREELANCER"
    assert res.get_json()["message"] == "프리랜서는 상차지를 바꿀 수 없어요"
    assert _stored(oid) == {}
    assert _save(client, oid, {"site_extra": []}).status_code != 403  # 상차지가 아닌 저장은 이 거절과 상관없다


def test_workers_and_load_for_uidless_items_in_one_request(app, client) -> None:
    """한 요청에 시공자(먼저 uid 를 단다)와 상차지가 같은 ``idx:N`` 으로 오면 둘 다 그 품목에 붙는다."""
    oid = _order_without_uid()
    _login(client)
    res = _save(client, oid, {"item_workers": {"idx:2": ["가짜최동욱"]}, "item_load": {"idx:2": 2}})
    assert res.status_code == 200, res.get_data(as_text=True)
    uids = _uids(oid)
    assert _stored(oid) == {uids[2]: 2}
    db_session.expire_all()
    assert db_session.get(Order, oid).structured_data["shipment"]["item_workers"][uids[2]] == ["가짜최동욱"]
