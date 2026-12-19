"""고객컨펌 뒤 손 파일로 최종 도면을 바꿔 올려도 그 장의 공장 지정이 풀리지 않는다(2026-12-19 태블릿 펜 후속).

손 파일 올림(``replace_of``)은 새 줄에 옛 장의 ``sheet_id · sig · item_uids`` 를 물려주지 않아, 2공장 장이 1공장으로 바뀌었다.
펜 저장(``test_drawing_final_pen``)과 같은 신원 잇기를 전달 길 한 곳에서 한다.

A. 2공장 장을 손 파일로 바꿔도 2공장 그대로 — 그 장의 2공장이 시트 줄 · 파일 key 줄 두 경우.
B. 음성 대조군 — 바꾸지 않은 장은 그대로 · ``NEW``(더하기) · 목록에 없는 key 는 신원을 물려받지 않는다.
C. 펜 저장의 같은 확인은 ``test_drawing_final_pen`` 이 맡는다(이제 전달 길 한 곳에서만 잇는다).
"""
from __future__ import annotations

import copy

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.final_pen_save import keep_picked_identity
from models import Order
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 픽스처
    key,
    last_transfer,
    login,
    make_order,
    manual_key,
    quiet,
    sd_of,
    send,
    team,
)


def _seed_second_factory(oid: int, by: str) -> None:
    """두 번째 장(s1)을 2공장으로 — ``by`` 가 sheet 면 시트 줄, file 이면 파일 key 줄로 정한다."""
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_current_files"][1].update({"sig": "sig-s1", "item_uids": ["u-7"]})
    sd["drawing_factory"] = {"sheets": {"s1": 2} if by == "sheet" else {},
                             "files": {key(oid, "s1"): 2} if by == "file" else {}, "at": "2026-12-01T00:00:00+00:00"}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _replace_second(client, oid: int, new_name: str = "s1-hand"):
    new_file = {"key": manual_key(oid, new_name), "filename": f"{new_name}.pdf", "replace_of": key(oid, "s1")}
    return send(client, "drawing", oid, manual=[new_file])


@pytest.mark.parametrize("by", ["sheet", "file"])
def test_manual_final_upload_keeps_second_factory(client, quiet, team, by):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    _seed_second_factory(oid, by)
    login(client, team.drawer)

    resp = _replace_second(client, oid)

    assert resp.status_code == 200, resp.get_json()
    after = sd_of(oid)
    assert last_transfer(after).get("final_upload") is True
    first, second = after["drawing_current_files"]
    assert second["key"] == manual_key(oid, "s1-hand")
    assert (second["sheet_id"], second["sig"], second["item_uids"]) == ("s1", "sig-s1", ["u-7"])
    assert sheet_factory(after, second) == 2 and sheet_factory(after, first) == 1
    assert "sheet_id" not in last_transfer(after)["files"][0]   # 이력의 보낸 파일 줄은 그대로(취소하면 옛 줄이 돌아온다)


def test_untouched_sheet_keeps_its_own_identity(client, quiet, team):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    _seed_second_factory(oid, "sheet")
    login(client, team.drawer)

    assert _replace_second(client, oid).status_code == 200

    first = sd_of(oid)["drawing_current_files"][0]
    assert first["key"] == key(oid, "s0") and first["sheet_id"] == "s0" and "item_uids" not in first


def test_pick_helper_skips_new_and_unknown_keys():
    old_files = [{"key": "a", "sheet_id": "s0", "sig": "x"}, {"key": "b", "sheet_id": "s1", "item_uids": ["u"]}]
    sd = {"drawing_current_files": [{"key": "n1"}, {"key": "n2"}, {"key": "n3"}]}

    keep_picked_identity({"n1": "NEW", "n2": "zzz", "n3": "b"}, old_files)(sd)

    assert sd["drawing_current_files"] == [{"key": "n1"}, {"key": "n2"}, {"key": "n3", "sheet_id": "s1", "item_uids": ["u"]}]


def test_pick_helper_does_not_touch_old_files():
    old_files = [{"key": "a", "sheet_id": "s0", "item_uids": ["u"]}]
    sd = {"drawing_current_files": [{"key": "n"}]}

    keep_picked_identity({"n": "a"}, old_files)(sd)
    sd["drawing_current_files"][0]["item_uids"].append("v")

    assert old_files == [{"key": "a", "sheet_id": "s0", "item_uids": ["u"]}]
