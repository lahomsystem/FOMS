"""도면팀 요청 서랍의 재시공 줄(사장님 12-21 "요청 알림에 재시공건도 받을 수 있게 해").

재시공 접수 알림(REMAKE_REGISTERED)이 '재시공' 줄로 보이고, 도면팀 몫(접수 · 도면 수정)이 남은 동안 미완료다.
처음 시공일은 이미 지났으므로 재방문 날로 본다.
"""

from __future__ import annotations

import datetime

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order
from tests.domains.test_drawing_request_drawer_api import _by_id, _get, _note, _set_sd, on, people  # noqa: F401 — fixture
from tests.support.drawing_fix_transfer_seed import make_order


def _remake(status, visit=""):
    return {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "no": 1, "status": status,
                                                  "visit": {"date": visit} if visit else {}}]}


def test_remake_registered_is_remake_row_open_until_it_leaves_drawing(client, on, people):
    me = people.me
    oid = make_order(2, stage="CONSTRUCTION", assignees=[me.id])
    order = db_session.get(Order, oid)
    order.erp_construction_date = get_today_kst() - datetime.timedelta(days=20)  # 처음 시공일은 이미 지남
    db_session.commit()
    visit = (get_today_kst() + datetime.timedelta(days=5)).isoformat()
    _set_sd(oid, remake=_remake("RECEIVED", visit))
    nid = _note(me.id, oid, "REMAKE_REGISTERED", 30, people.sales, title="재시공 — 정하늘", message="재시공 1회 안방장: 접수했습니다")
    it = _by_id(_get(client, me)[1]["data"]["items"])[nid]
    assert (it["src"], it["status"], it["due"], it["late"]) == ("remake", "open", visit, False)
    assert it["open_url"] == f"/erp/drawing-workbench/{oid}"

    _set_sd(oid, remake=_remake("DRAWING_FIX", visit))
    assert _by_id(_get(client, me)[1]["data"]["items"])[nid]["status"] == "open"
    _set_sd(oid, remake=_remake("TO_FACTORY", visit))  # 대조군 — 공장으로 넘어가면 도면팀 몫은 끝
    assert _by_id(_get(client, me)[1]["data"]["items"])[nid]["status"] == "done"


def test_remake_row_without_visit_day_is_not_dropped_as_late(client, on, people):
    me = people.me
    oid = make_order(2, stage="CONSTRUCTION", assignees=[me.id])
    order = db_session.get(Order, oid)
    order.erp_construction_date = get_today_kst() - datetime.timedelta(days=20)
    db_session.commit()
    _set_sd(oid, remake=_remake("TO_FACTORY"))
    nid = _note(me.id, oid, "REMAKE_REGISTERED", 30, people.sales)
    it = _by_id(_get(client, me)[1]["data"]["items"])[nid]
    assert (it["status"], it["due"], it["late"]) == ("done", "", False)  # 끝남 칩에 남는다(지난 시공일로 빠지지 않음)
