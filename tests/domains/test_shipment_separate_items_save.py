"""별도 시공 품목 표시(``separate_items``) — 제품별 시공자 ② 단계 뒤(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §5.3 ·
§8.4 · 답 1 "없애기").

어제(2026-12-03 별도 시공 ③ 단계) 세부 창 [별도 시공] 켜기가 쓰던 ``structured_data.shipment.separate_items`` 는:
- 저장 API 가 더 받지 않는다 — 캐시에 남은 옛 화면이 보내도 버린다(받는 칸 목록에서 뺐다).
- 이미 저장된 표시는 서버 소유 칸으로 남는다 — ERP 주문 폼 저장(PUT)이 옛 shipment 사본으로 되돌리지 않는다(대조군: 보호를 빼면 되돌아간다).
- 그 표시는 그 품목에 별도 이름이 든 것으로 옮겨 읽는다(§5.2 읽기 규칙 3) — 출고 화면 셈이 어제와 같다.
"""
from __future__ import annotations

import datetime
import itertools
import re

import pytest
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from db import db_session
from foms.api import erp_orders_structured
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.writer import ALLOWED_SETTINGS_KEYS, apply_shipment_settings
from models import Order, OrderScheduleDate, SystemSetting, User

_seq = itertools.count(1)
UID_OUR = "00000000-0000-4000-8000-0000000000a1"
UID_SEP = "00000000-0000-4000-8000-0000000000b2"
SETTINGS = {
    "construction_workers": [{"name": "가짜우리A", "capacity": 20, "off_dates": []}],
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


def _item(width: str, uid: str | None = None, **extra) -> dict:
    it = {"product_name": "가짜장", "spec_width": width, "quantity": 1, **extra}
    if uid:
        it["uid"] = uid
    return it


def _mixed_order(items: list[dict] | None = None, marks: list[str] | None = None,
                 workers: list[str] | None = None) -> int:
    """같이 든 주문(가짜우리A + 가짜행거외주) — 시공일 내일, 품목 9.0 · 7.0."""
    _settings_once()
    shipment: dict = {"construction_workers": workers or ["가짜우리A", "가짜행거외주"]}
    if marks is not None:
        shipment["separate_items"] = marks
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": "가짜같이", "phone": "010-0000-0000"}, "orderer": {"name": "가짜대리점"}},
        "workflow": {"stage": "CONSTRUCTION"},
        "items": items if items is not None else [_item("2700", UID_OUR), _item("2100", UID_SEP)],
        "site": {"address_full": "가짜시 가짜구 별도로 3"},
        "schedule": {"construction": {"date": _d(1), "time": "오전"}},
        "shipment": shipment,
    }
    order = Order(received_date=_d(), customer_name="가짜같이", phone="010-0000-0000", address="가짜시 가짜구 별도로 3",
                  product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="CONSTRUCTION")
    db_session.add(order)
    db_session.flush()
    if not db_session.query(OrderScheduleDate).filter_by(order_id=order.id, kind="construction").count():
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=_d(1), source="beta_schedule"))
    db_session.commit()
    return order.id


def _settings_once() -> None:
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
        db_session.commit()


def _login(client, *, role: str = "STAFF", team: str = "CS") -> User:
    n = next(_seq)
    user = User(username=f"sepitems_{n}", password=generate_password_hash("x"), role=role, team=team,
                name=f"가짜직원{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _save(client, oid: int, body: dict):
    return client.post(f"/api/erp/shipment/update/{oid}", json=body, headers={"X-Requested-With": "XMLHttpRequest"})


def _marks(oid: int) -> list:
    db_session.expire_all()
    return (db_session.get(Order, oid).structured_data.get("shipment") or {}).get("separate_items")


def _set_marks(oid: int, marks: list[str]) -> None:
    """어제 세부 창이 저장해 둔 표시(지금은 저장 API 로 못 쓴다) — DB 에 바로 둔다."""
    db_session.expire_all()
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["shipment"] = {**sd["shipment"], "separate_items": list(marks)}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


# ── 저장 API 는 더 받지 않는다 ──────────────────────────────────────────────────

def test_writer_and_api_drop_separate_items(app, client) -> None:
    assert "separate_items" not in ALLOWED_SETTINGS_KEYS
    sd = {"items": [_item("2700", UID_OUR)], "shipment": {"separate_items": [UID_OUR]}}
    assert apply_shipment_settings(sd, {"separate_items": []})["shipment"]["separate_items"] == [UID_OUR]  # 보낸 값은 버림
    oid = _mixed_order(marks=[UID_SEP])
    _login(client)
    res = _save(client, oid, {"separate_items": [], "construction_time": "오후 1시"})
    assert res.status_code == 200 and res.get_json()["success"] is True
    assert _marks(oid) == [UID_SEP]  # 저장된 표시는 그대로(옮겨 담기는 품목 칸을 처음 쓸 때)
    assert db_session.get(Order, oid).structured_data["shipment"]["construction_time"] == "오후 1시"


# ── ERP 주문 폼 저장 보호 ───────────────────────────────────────────────────────

def _form_put(client, oid: int, stale_shipment: dict):
    db_session.expire_all()
    sd = dict(db_session.get(Order, oid).structured_data)
    sd["shipment"] = stale_shipment  # 폼은 연 순간의 shipment 사본을 통째로 되실어 보낸다
    return client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd, "structured_schema_version": 1})


def _quiet_form_side_effects(monkeypatch) -> None:
    monkeypatch.setattr(erp_orders_structured, "_record_structured_events", lambda *a, **k: None)
    monkeypatch.setattr(erp_orders_structured, "_apply_structured_side_effects", lambda *a, **k: None)
    monkeypatch.setattr(erp_orders_structured, "_finalize_draft_state", lambda *a, **k: False)


def test_form_save_with_stale_shipment_copy_keeps_marks(app, client, monkeypatch) -> None:
    oid = _mixed_order(marks=[])
    _quiet_form_side_effects(monkeypatch)
    _login(client, role="ADMIN")
    stale = dict(db_session.get(Order, oid).structured_data["shipment"])  # 폼을 연 때 = 표시 없음
    _set_marks(oid, [UID_SEP])  # 그사이 어제 세부 창에서 켰다
    res = _form_put(client, oid, stale)
    assert res.status_code == 200, res.get_data(as_text=True)
    assert _marks(oid) == [UID_SEP]
    # 키가 아예 없는 사본도 그대로(지금 폼처럼 칸을 모르는 화면)
    stale.pop("separate_items", None)
    assert _form_put(client, oid, stale).status_code == 200 and _marks(oid) == [UID_SEP]


def test_form_save_would_revert_marks_without_server_owned_key(app, client, monkeypatch) -> None:
    """대조군: 서버 소유 칸 목록에서 separate_items 를 빼면 같은 폼 저장이 표시를 되돌린다 — 보호가 실제로 막고 있다."""
    oid = _mixed_order(marks=[UID_SEP])
    _quiet_form_side_effects(monkeypatch)
    _login(client, role="ADMIN")
    stale = {**db_session.get(Order, oid).structured_data["shipment"], "separate_items": []}
    owned = tuple(k for k in erp_orders_structured._SHIPMENT_SERVER_OWNED_KEYS if k != "separate_items")
    monkeypatch.setattr(erp_orders_structured, "_SHIPMENT_SERVER_OWNED_KEYS", owned)
    assert _form_put(client, oid, stale).status_code == 200
    assert _marks(oid) == []


def test_other_writers_do_not_carry_shipment_block() -> None:
    """같은 사고가 날 다른 길 — 주문 복사는 shipment 를 옮기지 않는다(허용 목록), 초안 자동 저장은 초안에만 쓴다."""
    import inspect

    from foms.services import order_copy

    src = inspect.getsource(order_copy)
    assert "_COPY_KEYS" in src and "shipment" not in src
    put_src = inspect.getsource(erp_orders_structured._force_preserve_as_server_state)
    assert "_SHIPMENT_SERVER_OWNED_KEYS" in put_src and "separate_items" in erp_orders_structured._SHIPMENT_SERVER_OWNED_KEYS


# ── 표시가 남은 주문의 출고 화면 셈 ───────────────────────────────────────────────

def _day_html(client) -> str:
    dc.reset_dashboard_cache_runtime_for_tests()
    return client.get(f"/erp/shipment?date={_d(1)}").get_data(as_text=True)


def _remaining(html: str) -> str:
    row = html[html.index(f'<span class="remaining-panel-date">{_d(1)}</span>'):]
    return re.search(r"자수 ([\d.]+)<", row[:row.index("</tr>")]).group(1)


def test_stored_marks_still_change_counts_on_the_shipment_screen(app, client) -> None:
    oid = _mixed_order()
    _login(client, role="ADMIN")
    html = _day_html(client)
    row = html[html.index(f'id="shipment-row-{oid}"'):]
    assert "품목 나누기 필요" in row[:row.index("</tr>")] and _remaining(html) == "4.0"  # 20 − 16(전부 우리 것)
    _set_marks(oid, [UID_SEP])
    html = _day_html(client)
    row = html[html.index(f'id="shipment-row-{oid}"'):]
    assert "품목 나누기 필요" not in row[:row.index("</tr>")] and _remaining(html) == "11.0"  # 20 − 9(우리 품목만)
    assert "shipment-row--sep" not in row[:300]
    # 그날 품목을 전부 표시한 주문은 그날 줄이 별도 묶음으로 간다(어제 답 §2.1-4) — 남은 자수에서 안 빼고 묶음 합계에 든다
    _set_marks(oid, [UID_OUR, UID_SEP])
    html = _day_html(client)
    assert "shipment-row--sep" in html[html.index(f'id="shipment-row-{oid}"'):][:300]
    assert "별도 시공 1건 · 건수 제외 · 합계 16.0자" in html and _remaining(html) == "20.0"
