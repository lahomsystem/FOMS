"""그림이 없는 시트는 서버도 다시 걸러 보내지 않는다(설계서 2026-12-16-blank-drawing-sheets_SPEC.md (A) 3).

화면(save-send.js)이 이미 빼지만, 옛 화면 · 다른 길로 들어온 대기 그림이 영업에 나가지 않게 두 길 모두에서 막는다.
"""
from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order
from tests.domains.test_drawing_route_version_bump import _as, _key, _order, _user, storage  # noqa: F401

NOTHING = "보낼 도면이 없어요. 그림이 없는 시트는 보내지 않아요."
LINE = [{"id": "o1", "type": "line", "pts": [0, 0, 10, 10]}]
PRESET_ONLY = [{"id": "t1", "type": "text", "text": "[SR]\n"}]


def _seed(oid, sheets, pending_ids):
    """sheets: {id: objects}. 대기함에는 pending_ids 의 그림이 들어 있다(시트 목록에 없어도 된다)."""
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_wizard"] = {"sheets": [{"id": i, "name": i, "objects": o} for i, o in sheets.items()],
                            "pending": {i: {"key": _key(oid, f"{i}.png"), "filename": f"{i}.png"} for i in pending_ids}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _setup(client, tag):
    sales = _user(f"bs_sales_{tag}", role="STAFF", team="SALES")
    drafter = _user(f"bs_draw_{tag}", role="STAFF", team="DRAWING")
    oid = _order(sales[0], drafter[0], stage="CONFIRM")
    _as(client, drafter)
    return oid


def _sent_keys(oid):
    db_session.expire_all()
    sd = db_session.get(Order, oid).structured_data
    return [f["key"] for f in sd.get("drawing_current_files") or []]


# ---- transfer-drawing (pending_sheet_ids) ----

def _transfer(client, oid, ids, files=()):
    return client.post(f"/api/orders/{oid}/transfer-drawing",
                       json={"note": "", "files": list(files), "pending_sheet_ids": ids, "mode": ""})


def test_transfer_drawing_drops_blank_sheet_and_sends_the_rest(client, storage):  # noqa: F811
    oid = _setup(client, "t1")
    _seed(oid, {"s-1": LINE, "s-2": PRESET_ONLY, "s-3": []}, ["s-1", "s-2", "s-3"])
    r = _transfer(client, oid, ["s-1", "s-2", "s-3"])
    assert r.status_code == 200, r.get_json()
    assert _sent_keys(oid) == [_key(oid, "s-1.png")]


def test_transfer_drawing_only_blank_sheets_is_400_with_notice(client, storage):  # noqa: F811
    oid = _setup(client, "t2")
    _seed(oid, {"s-1": PRESET_ONLY, "s-2": []}, ["s-1", "s-2"])
    r = _transfer(client, oid, ["s-1", "s-2"])
    assert r.status_code == 400
    assert r.get_json() == {"success": False, "message": NOTHING}
    assert _sent_keys(oid) == []


def test_transfer_drawing_blank_sheet_with_manual_file_still_sends_the_manual_file(client, storage):  # noqa: F811
    oid = _setup(client, "t4")
    _seed(oid, {"s-1": PRESET_ONLY}, ["s-1"])
    manual = {"key": f"orders/{oid}/drawing_gateway/revisions/m.png", "filename": "m.png"}
    r = _transfer(client, oid, ["s-1"], files=[manual])
    assert r.status_code == 200, r.get_json()
    assert _sent_keys(oid) == [manual["key"]]


def test_transfer_drawing_sheet_not_found_is_not_dropped(client, storage):  # noqa: F811
    """시트 목록에서 못 찾은 대기 그림은 빈 시트로 치지 않는다 — 판정이 아니라 다른 규칙(삭제된 시트)이 맡는다."""
    oid = _setup(client, "t3")
    _seed(oid, {"s-1": LINE}, ["s-1", "s-9"])
    r = _transfer(client, oid, ["s-1", "s-9"])
    assert r.status_code == 200, r.get_json()
    assert _key(oid, "s-1.png") in _sent_keys(oid)


# ---- drawing-wizard/transfer-pending ----

def _transfer_pending(client, oid):
    return client.post(f"/api/orders/{oid}/drawing-wizard/transfer-pending", json={})


def test_transfer_pending_drops_blank_sheet_and_keeps_it_waiting(client, storage):  # noqa: F811
    oid = _setup(client, "p1")
    _seed(oid, {"s-1": LINE, "s-2": PRESET_ONLY}, ["s-1", "s-2"])
    r = _transfer_pending(client, oid)
    assert r.status_code == 200, r.get_json()
    assert _sent_keys(oid) == [_key(oid, "s-1.png")]
    db_session.expire_all()
    left = db_session.get(Order, oid).structured_data["drawing_wizard"]["pending"]
    assert list(left) == ["s-2"]          # 빈 시트의 대기 그림은 지우지 않고 대기함에 둔다


def test_transfer_pending_only_blank_sheets_is_400_with_notice(client, storage):  # noqa: F811
    oid = _setup(client, "p2")
    _seed(oid, {"s-1": PRESET_ONLY, "s-2": []}, ["s-1", "s-2"])
    r = _transfer_pending(client, oid)
    assert r.status_code == 400
    assert r.get_json() == {"success": False, "message": NOTHING}
    assert _sent_keys(oid) == []


def test_transfer_pending_without_blank_sheet_is_unchanged(client, storage):  # noqa: F811
    oid = _setup(client, "p3")
    _seed(oid, {"s-1": LINE, "s-2": LINE}, ["s-1", "s-2"])
    r = _transfer_pending(client, oid)
    assert r.status_code == 200, r.get_json()
    assert _sent_keys(oid) == [_key(oid, "s-1.png"), _key(oid, "s-2.png")]
    db_session.expire_all()
    assert not db_session.get(Order, oid).structured_data["drawing_wizard"].get("pending")
