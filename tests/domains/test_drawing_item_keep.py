"""도면을 파일로 바꿔 올려도 어느 제품 도면인지 잃지 않는다(설계서 2026-12-30-drawing-item-link-keep §3-1).

되돌리면 실패: 생산 단계 전체 교체 · 최종 도면 한 장 교체(화면이 실제로 보내는 값 — ``replace_of`` 없이 교체 대상만) · 고객컨펌 전
한 장 교체에서 새 파일이 바뀌는 도면의 제품을 이어받는다. 이어받은 주문은 제품 시공일만 나눠도 생산 날짜 묶음이 갈린다.
음성 대조군 — 새로 더한 도면 · 짝이 확실하지 않은 도면은 남의 제품을 물려받지 않고, 건드리지 않은 도면은 그대로다.
"""

from __future__ import annotations

import copy

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.production.date_groups import date_groups, group_files
from models import Order
from tests.support.drawing_fix_transfer_seed import acked_idents, key, login, make_order, manual_key, quiet, sd_of, seed_pending, send, team  # noqa: F401

U1, U2, U3 = (f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2, 3))
NAMES = ("냉장고장", "홈바장", "파우더장")


def _items(n: int = 3, *, uid: bool = True) -> list[dict]:
    rows = [{"uid": u, "product_name": name, "spec_width": "1200", "quantity": 1} for u, name in zip((U1, U2, U3), NAMES)][:n]
    return rows if uid else [{k: v for k, v in row.items() if k != "uid"} for row in rows]


def _order(team, stage: str, *, status: str = "CONFIRMED", drawings: int = 3, items: list[dict] | None = None, **sd) -> int:
    """마법사 도면(시트 j → 제품 j)을 이미 보낸 주문."""
    sheets = [{"id": f"s{j}", "name": f"시트{j}", "form": {}, "product_index": j,
               "objects": [{"id": "o1", "type": "line", "pts": [0, 0, 10, 10]}]} for j in range(drawings)]
    return make_order(drawings, stage=stage, assignees=[team.drawer.id], extra={
        "items": _items() if items is None else items, "drawing_status": status, "drawing_wizard": {"v": 1, "sheets": sheets, "pending": {}},
        "schedule": {"construction": {"date": "2026-12-28"}}, **sd})


def _new(oid: int, name: str, old: str | None = None) -> dict:
    return {"key": manual_key(oid, name), "filename": f"{name}.pdf", **({"replace_of": old} if old else {})}


def _uids(oid: int) -> dict[str, list | None]:
    return {f["filename"].split(".")[0]: f.get("item_uids") for f in sd_of(oid)["drawing_current_files"]}


def _ok(res) -> None:
    assert res.status_code == 200, res.get_json()


def _patch(oid: int, change) -> None:
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    change(sd)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


@pytest.mark.parametrize("stage", ["PRODUCTION", "CONSTRUCTION"])
def test_replacing_every_sheet_in_production_keeps_items_and_splits_by_day(client, team, quiet, stage):
    oid = _order(team, stage)
    login(client, team.drawer)
    files = [_new(oid, "a", key(oid, "s0")), _new(oid, "c", key(oid, "s2")), _new(oid, "b", key(oid, "s1"))]
    _ok(send(client, "drawing", oid, manual=files, mode="REPLACE_ALL", ack_worked=acked_idents(oid), ack_order_made=True))
    assert _uids(oid) == {"a": [U1], "c": [U3], "b": [U2]}
    assert date_groups(sd_of(oid)) == []

    _patch(oid, lambda sd: sd["items"][0].update(construction_date="2027-01-06"))   # 영업은 제품 시공일만 바꾼다
    sd = sd_of(oid)
    shown = {g.day: [f["filename"] for f in group_files({"date_group": g}, sd["drawing_current_files"])] for g in date_groups(sd)}
    assert shown == {"2026-12-28": ["b.pdf", "c.pdf"], "2027-01-06": ["a.pdf"]}


def test_links_survive_file_after_file(client, team, quiet):
    oid = _order(team, "PRODUCTION")
    login(client, team.drawer)
    old = key(oid, "s1")
    for name in ("b1", "b2", "b3"):
        _ok(send(client, "drawing", oid, manual=[_new(oid, name, old)], ack_worked=acked_idents(oid)))
        old = manual_key(oid, name)
    assert _uids(oid) == {"s0": None, "b3": [U2], "s2": None}


def test_final_upload_keeps_item_and_factory_with_what_the_window_sends(client, team, quiet):
    """최종 도면 올리기 창은 ``replace_of`` 를 보내지 않는다 — 교체 대상 하나와 파일 하나면 그 짝이다."""
    oid = _order(team, "CONFIRM", drawing_factory={"sheets": {"s1": 2}, "files": {}, "at": "2026-12-01T00:00:00+00:00"})
    login(client, team.drawer)
    _ok(send(client, "drawing", oid, manual=[_new(oid, "b")], mode="REPLACE", is_retransfer=True, replace_target_keys=[key(oid, "s1")]))
    sd = sd_of(oid)
    assert _uids(oid) == {"s0": None, "b": [U2], "s2": None}
    assert [sheet_factory(sd, f) for f in sd["drawing_current_files"]] == [1, 2, 1]


def test_before_customer_confirm_one_for_one(client, team, quiet):
    oid = _order(team, "DRAWING", status="TRANSFERRED")
    login(client, team.drawer)
    _ok(send(client, "drawing", oid, manual=[_new(oid, "c")], mode="REPLACE", is_retransfer=True, replace_target_keys=[key(oid, "s2")]))
    assert _uids(oid)["c"] == [U3] and "sheet_id" not in sd_of(oid)["drawing_current_files"][2]


@pytest.mark.parametrize("stage, status", [("CONFIRM", "CONFIRMED"), ("DRAWING", "TRANSFERRED")])
def test_unsure_pairs_are_left_empty(client, team, quiet, stage, status):
    """전체 교체 · 바꿀 도면이 여럿이면 놓인 차례만으로 제품을 정하지 않는다."""
    login(client, team.drawer)
    for body in ({"mode": "REPLACE_ALL"}, {"mode": "REPLACE", "is_retransfer": True, "targets": ("s0", "s1")}):
        oid = _order(team, stage, status=status)
        targets = [key(oid, s) for s in body.get("targets", ())]
        _ok(send(client, "drawing", oid, manual=[_new(oid, "x"), _new(oid, "y")], replace_target_keys=targets,
                 **{k: v for k, v in body.items() if k != "targets"}))
        assert (_uids(oid)["x"], _uids(oid)["y"]) == (None, None)


def test_added_drawing_does_not_borrow_an_item(client, team, quiet):
    oid = _order(team, "PRODUCTION")
    login(client, team.drawer)
    _ok(send(client, "drawing", oid, manual=[_new(oid, "x", "NEW")]))
    assert _uids(oid) == {"s0": None, "s1": None, "s2": None, "x": None}


def test_single_item_order_and_last_drawing(client, team, quiet):
    login(client, team.drawer)
    oid = _order(team, "CONFIRM", items=_items(1), drawings=1)
    _ok(send(client, "drawing", oid, manual=[_new(oid, "x"), _new(oid, "y")], mode="REPLACE_ALL"))
    assert _uids(oid) == {"x": [U1], "y": [U1]}
    oid = _order(team, "CONFIRM", drawings=1)   # 제품은 셋, 도면은 한 장 — 한 장을 한 장으로
    _ok(send(client, "drawing", oid, manual=[_new(oid, "z")], mode="REPLACE_ALL"))
    assert _uids(oid) == {"z": [U1]}


def test_wizard_sheet_is_stamped_and_follows_moved_items(client, team, quiet):
    """마법사 도면도 보낼 때 고유번호를 적어, 제품 줄 차례가 바뀐 뒤에도 같은 제품을 가리킨다."""
    oid = _order(team, "PRODUCTION")
    login(client, team.drawer)
    _ok(send(client, "drawing", oid, "s0", ack_worked=acked_idents(oid)))
    assert _uids(oid)["s0-v2"] == [U1]
    _patch(oid, lambda sd: sd["items"].reverse())
    seed_pending(oid, "s0", version="v3")
    _ok(client.post(f"/api/orders/{oid}/drawing-wizard/transfer-pending", json={"note": "다시", "ack_worked": acked_idents(oid)}))
    assert _uids(oid)["s0-v3"] == [U1]


def test_item_without_number_gets_one(client, team, quiet):
    oid = _order(team, "PRODUCTION", items=_items(uid=False))
    login(client, team.drawer)
    _ok(send(client, "drawing", oid, manual=[_new(oid, "b", key(oid, "s1"))], ack_worked=acked_idents(oid)))
    items, uids = sd_of(oid)["items"], _uids(oid)["b"]
    assert uids == [items[1]["uid"]] and len(uids[0]) == 36 and "uid" not in items[0]


def test_cancel_brings_the_old_link_back(client, team, quiet):
    oid = _order(team, "DRAWING", status="TRANSFERRED")
    before = copy.deepcopy(sd_of(oid)["drawing_current_files"])
    login(client, team.drawer)
    _ok(send(client, "drawing", oid, manual=[_new(oid, "c")], mode="REPLACE", is_retransfer=True, replace_target_keys=[key(oid, "s2")]))
    _ok(client.post(f"/api/orders/{oid}/cancel-transfer", json={"note": "취소"}))
    assert sd_of(oid)["drawing_current_files"] == before


def test_picked_item_is_saved_by_number_not_by_line(client, team, quiet):
    """시공일이 나뉜 주문에서 사람이 고른 제품도 줄 번호가 아니라 고유번호로 남는다."""
    items = _items(uid=False)
    items[0]["construction_date"] = "2027-01-06"
    oid = _order(team, "PRODUCTION", items=items)
    login(client, team.drawer)
    new = _new(oid, "b", key(oid, "s1"))
    _ok(send(client, "drawing", oid, manual=[new], item_links={new["key"]: ["idx:0"]}, ack_worked=acked_idents(oid)))
    assert _uids(oid)["b"] == [sd_of(oid)["items"][0]["uid"]]
