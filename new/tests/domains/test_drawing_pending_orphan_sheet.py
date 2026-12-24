"""탭 ×로 지운 시트의 대기 그림이 작업실 전달에 다시 실리지 않는다(운영 6102, 2026-12-08)."""
from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order
from foms.api.drawing.wizard import _alive_pending_list, _pending_list
from tests.domains.test_drawing_route_version_bump import _as, _key, _order, _user, storage  # noqa: F401


def _pend(*ids):
    return {i: {"key": f"k/{i}.png", "filename": f"{i}.png"} for i in ids}


def test_alive_pending_list_drops_deleted_sheet():
    sd = {"drawing_wizard": {"sheets": [{"id": "s-1"}], "pending": _pend("s-1", "s-2")}}
    assert [p["sheet_id"] for p in _alive_pending_list(sd)] == ["s-1"]
    assert [p["sheet_id"] for p in _pending_list(sd)] == ["s-1", "s-2"]  # 원래 함수는 그대로


def test_alive_pending_list_unchanged_without_sheets_list():
    for sheets in ({}, {"sheets": None}, {"sheets": "x"}):
        sd = {"drawing_wizard": {**sheets, "pending": _pend("s-1", "s-2")}}
        assert len(_alive_pending_list(sd)) == 2


def _seed(oid, sheet_ids, pending_ids):
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_wizard"] = {"sheets": [{"id": i, "name": i, "objects": [{"id": "o1", "type": "line", "pts": [0, 0, 10, 10]}]} for i in sheet_ids],
                            "pending": {i: {"key": _key(oid, f"{i}.png"), "filename": f"{i}.png"}
                                        for i in pending_ids}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def test_transfer_pending_skips_deleted_sheet_but_sends_alive(client, storage):  # noqa: F811
    sales = _user("po_sales", role="STAFF", team="SALES")
    drafter = _user("po_draw", role="STAFF", team="DRAWING")
    oid = _order(sales[0], drafter[0], stage="CONFIRM")
    _seed(oid, ["s-1"], ["s-1", "s-2"])
    _as(client, drafter)
    r = client.post(f"/api/orders/{oid}/drawing-wizard/transfer-pending", json={})
    assert r.status_code == 200, r.get_json()
    sd = db_session.get(Order, oid).structured_data
    assert [f["key"] for f in sd["drawing_current_files"]] == [_key(oid, "s-1.png")]


def test_transfer_pending_only_deleted_sheet_is_nothing_to_send(client, storage):  # noqa: F811
    sales = _user("po_sales2", role="STAFF", team="SALES")
    drafter = _user("po_draw2", role="STAFF", team="DRAWING")
    oid = _order(sales[0], drafter[0], stage="CONFIRM")
    _seed(oid, ["s-1"], ["s-2"])
    _as(client, drafter)
    r = client.post(f"/api/orders/{oid}/drawing-wizard/transfer-pending", json={})
    assert r.status_code == 400
