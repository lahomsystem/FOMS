"""도면팀 받은 요청 서랍 — 시공일 지난 줄의 [확인](사장님 12-23 "확인 하면 없어지게 해").

누른 사람의 서랍에서만 빠지고 주문 · 요청 기록 · 남의 알림은 그대로인지, 아무나 못 누르는지 본다.
"""
from __future__ import annotations

import copy
import datetime

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import NotificationUserState, Order
from tests.domains.test_drawing_request_drawer_api import (  # noqa: F401 — on · people 은 픽스처
    URL, _by_id, _factory_req, _get, _note, _set_sd, on, people)
from tests.support.drawing_fix_transfer_seed import login, make_order


def _dismiss(client, user, ids, headers=None):
    login(client, user)
    return client.post(URL + "/dismiss", json={"note_ids": ids},
                       headers={"X-FOMS-Notification-Write": "1"} if headers is None else headers)


def _late_and_future(people):
    """시공일 지난 주문 · 앞으로 시공할 주문에 안 끝난 공장 요청 하나씩 — 두 도면팀 사람이 받는다."""
    out = []
    for i, days in enumerate((-3, 3)):
        oid = make_order(3, assignees=[people.me.id])
        db_session.get(Order, oid).erp_construction_date = (get_today_kst() + datetime.timedelta(days=days)).isoformat()
        db_session.commit()
        _set_sd(oid, drawing_fix={"requests": [_factory_req(f"d{i}", people.maker, 100)]})
        nid = _note(people.me.id, oid, "DRAWING_FACTORY_REQUEST", 100.2, people.maker)
        db_session.add(NotificationUserState(notification_id=nid, user_id=people.other.id, recipient_source="TEAM"))
        db_session.commit()
        out.append((oid, nid))
    return out


def _ids(client, user):
    return set(_by_id(_get(client, user)[1]["data"]["items"]))


def test_confirm_removes_late_row_only_for_the_person_who_pressed(client, on, people):
    (late_oid, late), (_oid, future) = _late_and_future(people)
    before = copy.deepcopy(db_session.get(Order, late_oid).structured_data)
    assert {late, future} <= _ids(client, people.me)
    resp = _dismiss(client, people.me, [late, future])
    assert resp.status_code == 200 and resp.get_json()["data"] == {"count": 2}
    assert _ids(client, people.me) == {future}  # 앞으로 시공할 안 끝난 요청은 보관해도 남는다(음성 대조)
    assert {late, future} <= _ids(client, people.other) and {late, future} <= _ids(client, people.admin)
    db_session.expire_all()
    assert db_session.get(Order, late_oid).structured_data == before
    # 같은 주문에 새 요청이 오면 다시 뜬다
    fresh = _note(people.me.id, late_oid, "DRAWING_FACTORY_REQUEST", 9000, people.maker)
    assert _ids(client, people.me) == {future, fresh}


def test_admin_confirm_hides_late_row_from_admin_only(client, on, people):
    (_a, late), (_b, future) = _late_and_future(people)
    assert _dismiss(client, people.admin, [late, future]).status_code == 200
    assert _ids(client, people.admin) == {future}
    assert {late, future} <= _ids(client, people.me)
    db_session.expire_all()
    team = db_session.query(NotificationUserState).filter(NotificationUserState.user_id != people.admin.id).all()
    assert team and all(s.read_at is None and s.archived_at is None for s in team)
    mine = db_session.query(NotificationUserState).filter_by(user_id=people.admin.id).all()
    assert len(mine) == 2 and all(s.read_at and s.archived_at for s in mine)  # 종 숫자에 잡히지 않는다
    assert _dismiss(client, people.admin, [late]).status_code == 200  # 두 번 눌러도 줄이 늘지 않는다
    assert db_session.query(NotificationUserState).filter_by(user_id=people.admin.id).count() == 2


def test_confirm_refuses_bad_callers_and_bodies(client, on, people):
    (_a, late), _future = _late_and_future(people)
    assert _dismiss(client, people.sales, [late]).status_code == 403
    assert _dismiss(client, people.me, [late], headers={}).status_code == 403
    for bad in ([], ["1"], [True], None, "1"):
        assert _dismiss(client, people.me, bad).status_code == 400
    sales_only = _note(people.sales.id, None, "URGENT_MENTION", 500, people.maker)
    assert _dismiss(client, people.me, [sales_only]).status_code == 404
    assert _dismiss(client, people.admin, [sales_only]).status_code == 404
    assert late in _ids(client, people.me)


def test_confirm_is_404_when_switch_off(client, people):
    assert _dismiss(client, people.me, [1]).status_code == 404
