"""시공일이 바뀌면 도면팀 화면에 파란 전체 화면 알림이 뜨고, 서랍 맨 위에 [확인]을 누를 때까지 남는다."""

from __future__ import annotations

import copy
import datetime
from pathlib import Path

import pytest

from db import db_session
from foms.services.notifications import drawing_date_change as alert
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications import escalation
from foms.services.notifications.type_catalog import is_list_only
from models import Notification, NotificationUserState, Order
from tests.domains.test_drawing_request_drawer_api import _get, on, people  # noqa: F401 — fixture
from tests.domains.test_shipment_change_notification import _make_order, _make_undated_order, _move_construction_date
from tests.support.session_login import login_user

TYPE = "DRAWING_DATE_CHANGED"
WRITE = {"X-FOMS-Notification-Write": "1"}


@pytest.fixture
def sent(monkeypatch):
    calls = []
    monkeypatch.setattr(alert, "emit_erp_notification_to_users", lambda ids, payload: calls.append((ids, payload)))
    return calls


def _notes(order_id):
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=order_id, notification_type=TYPE).order_by(Notification.id).all()


def _rows(client, user):
    return [it for it in _get(client, user)[1]["data"]["items"] if it["src"] == "date"]


def test_every_drafter_gets_urgent_window_and_admin_does_not(app, people, sent):
    order = _make_order("2026-08-05", customer_name="김도면고객")
    with app.app_context():
        _move_construction_date(order, "2026-08-12")
    (note,) = _notes(order.id)
    assert (note.title, note.message) == ("시공일 변경 — 김도면고객", f"주문 #{order.id} — 시공일 8/5 → 8/12")
    got = {s.user_id for s in db_session.query(NotificationUserState).filter_by(notification_id=note.id)}
    assert {people.me.id, people.other.id} <= got
    assert not {people.admin.id, people.sales.id} & got
    ((ids, payload),) = sent
    assert set(ids) == got
    assert (payload["urgent"], payload["notification_id"], payload["notification_type"]) == (True, note.id, TYPE)
    assert is_list_only(TYPE, note.title, None)  # 폰은 울리지 않는다


@pytest.mark.parametrize("stage, count", [("MEASURE", 1), ("DRAWING", 1), ("PRODUCTION", 1), ("CONSTRUCTION", 1),
                                          ("CS", 0), ("COMPLETED", 0)])
def test_only_orders_before_construction_end(app, people, stage, count):
    order = _make_order("2026-08-05")
    order.structured_data = {**order.structured_data, "workflow": {"stage": stage}}
    order.erp_stage_code = stage
    db_session.commit()
    _move_construction_date(order, "2026-08-12")
    assert len(_notes(order.id)) == count


def test_first_date_is_silent_and_removed_date_is_not(app, people):
    order = _make_undated_order()
    _move_construction_date(order, "2026-08-12")
    assert _notes(order.id) == []
    _move_construction_date(order, "")
    (note,) = _notes(order.id)
    assert note.message.endswith("시공일 8/12 → 미정")


def test_rollback_sends_nothing(app, people, sent):
    order = _make_order("2026-08-05")
    order.structured_data = {**order.structured_data, "schedule": {"construction": {"date": "2026-08-12"}}}
    order.scheduled_date = "2026-08-12"
    db_session.flush()
    db_session.rollback()
    db_session.commit()
    assert _notes(order.id) == [] and sent == []


def test_unread_alert_is_not_escalated(app, people):
    order = _make_order("2026-08-05")
    _move_construction_date(order, "2026-08-12")
    note = _notes(order.id)[0]
    note.created_at = now_utc_naive() - datetime.timedelta(hours=3)
    db_session.commit()
    assert note.id not in {n.id for _state, n in escalation._urgent_pending_query(db_session)}


def test_pending_urgent_shows_it_again_until_ack(client, people):
    order = _make_order("2026-08-05")
    _move_construction_date(order, "2026-08-12")
    note = _notes(order.id)[0]
    login_user(client, people.me)
    url = "/erp/api/notifications/pending-urgent"
    assert [it["notification_id"] for it in client.get(url).get_json()["data"]["items"]] == [note.id]
    assert client.post(f"/erp/api/notifications/{note.id}/ack", headers=WRITE).status_code == 200
    assert client.get(url).get_json()["data"]["items"] == []


def test_drawer_row_stays_after_window_ack_and_leaves_on_drawer_confirm(client, on, people):
    order = _make_order("2026-08-05", customer_name="서랍고객")
    oid = order.id
    _move_construction_date(order, "2026-08-12")
    login_user(client, people.me)
    client.post(f"/erp/api/notifications/{_notes(oid)[0].id}/ack", headers=WRITE)
    _move_construction_date(db_session.get(Order, oid), "2026-08-20")
    assert len(_notes(oid)) == 2  # 바뀔 때마다 새 창
    (row,) = _rows(client, people.me)  # 서랍은 주문마다 한 줄, 처음 날짜 → 마지막 날짜
    assert (row["text"], row["status"], row["customer"]) == ("8/5 → 8/20", "new", "서랍고객")
    assert row["open_url"] == f"/erp/drawing-workbench/{oid}"
    assert len(_rows(client, people.admin)) == 1  # 관리자는 서랍에서 본다
    login_user(client, people.me)
    done = client.post("/erp/api/drawing-workbench/request-drawer/dismiss", json={"note_ids": row["note_ids"]}, headers=WRITE)
    assert done.get_json()["success"] is True
    assert _rows(client, people.me) == []
    assert len(_rows(client, people.other)) == 1 and len(_rows(client, people.admin)) == 1  # 남의 서랍은 그대로


def test_admin_confirm_hides_only_from_admin(client, on, people):
    order = _make_order("2026-08-05")
    _move_construction_date(order, "2026-08-12")
    (row,) = _rows(client, people.admin)
    client.post("/erp/api/drawing-workbench/request-drawer/dismiss", json={"note_ids": row["note_ids"]}, headers=WRITE)
    assert _rows(client, people.admin) == [] and len(_rows(client, people.me)) == 1


def test_moved_back_shows_last_change(client, on, people):
    order = _make_order("2026-08-05")
    _move_construction_date(order, "2026-08-12")
    _move_construction_date(order, "2026-08-05")
    assert _rows(client, people.me)[0]["text"] == "8/12 → 8/5"


def _change_with_savepoint(order_id, to_date, *, change_inside):
    """시공일을 바꾸는 저장 안에서 감사 기록처럼 작은 저장점을 한 번 연다."""
    from sqlalchemy.orm.attributes import flag_modified

    order = db_session.get(Order, order_id)
    document = copy.deepcopy(order.structured_data)
    document["schedule"]["construction"]["date"] = to_date
    if not change_inside:
        order.structured_data = document
        flag_modified(order, "structured_data")
        db_session.flush()
    with db_session.begin_nested():
        if change_inside:
            order.structured_data = document
            flag_modified(order, "structured_data")
        db_session.flush()


@pytest.mark.parametrize("change_inside", [False, True])
def test_savepoint_inside_one_save_makes_one_alert_after_the_real_commit(app, people, sent, change_inside):
    order_id = _make_order("2026-08-05").id
    with app.app_context():
        _change_with_savepoint(order_id, "2026-08-12", change_inside=change_inside)
        assert sent == []
        db_session.commit()
    assert len(_notes(order_id)) == 1
    assert len(sent) == 1


def test_rolled_back_save_sends_nothing(app, people, sent):
    order_id = _make_order("2026-08-05").id
    with app.app_context():
        _change_with_savepoint(order_id, "2026-08-12", change_inside=False)
        db_session.rollback()
        db_session.commit()
    assert _notes(order_id) == [] and sent == []


def test_drawer_loads_the_date_section_before_the_drawer_itself():
    """서랍 본문이 먼저 뜨면 맨 위 '시공일 변경' 칸을 그릴 함수가 없다."""
    root = Path(__file__).resolve().parents[2]
    page = (root / "templates/drawing/partials/workbench_request_drawer.html").read_text(encoding="utf-8")
    date_js, drawer_js = "js/drawing/workbench-request-drawer-date.js", "js/drawing/workbench-request-drawer.js"
    assert 0 < page.index(date_js) < page.index(drawer_js)
    assert (root / "static" / date_js).is_file()
