"""바로 반영 창에서 공장을 함께 고른다(사장님 2026-12-22 "바로 반영 창에서만 같이 고르게").

생산 · 시공 단계 바로 반영 전달(``transfer-drawing`` · ``drawing-wizard/transfer-pending``)이 몸 ``sheet_factories`` 를 받아
한 요청 · 한 tx 에서 도면과 공장을 함께 바꾼다(:mod:`foms.services.orders.drawing_hotfix_factory`).

A. 시공 단계 바로 반영 + 2공장 → 1공장이 한 요청에서 적힌다 · 이벤트 · 감사 한 줄씩(두 길). 손 파일은 새 key 로 고른다.
B. 값이 없거나 빈 목록이면 지금과 같다(공장 그대로 · 공장 이벤트 없음).
C. 일이 시작된 장을 옮기면 409 ``SHEET_HAS_WORK`` — 도면도 안 바뀌고 거절 감사 한 줄만. 모양이 틀리면 400.
D. 바로 반영이 아닌 전달(도면 · 고객컨펌 단계)의 값은 무시한다(음성 대조군).
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_factory import SHEET_FACTORY_EVENT, SHEET_FACTORY_REFUSED, sheet_factory
from models import OrderEvent, SecurityLog
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401  quiet · team = 시험 준비물
    key,
    last_transfer,
    login,
    make_order,
    manual_key,
    patch,
    put_mark,
    quiet,
    sd_of,
    send,
    team,
)

PATHS = ("drawing", "pending")


def _code(res) -> str | None:
    return ((res.get_json() or {}).get("data") or {}).get("code")


def _events(oid: int) -> list[OrderEvent]:
    db_session.expire_all()
    return db_session.query(OrderEvent).filter_by(order_id=oid, event_type=SHEET_FACTORY_EVENT).all()


def _audits(oid: int, action: str) -> int:
    return db_session.query(SecurityLog).filter_by(target_type="order", target_id=oid, action=action).count()


@pytest.mark.parametrize("path", PATHS)
def test_construction_hotfix_moves_second_factory_to_first_in_one_request(client, quiet, team, path):
    oid = make_order(stage="CONSTRUCTION", assignees=(team.drawer.id,))
    patch(oid, drawing_factory={"sheets": {"s1": 2}, "files": {}})
    login(client, team.drawer)

    res = send(client, path, oid, "s1", ack_order_made=True, sheet_factories=[{"sheet_id": "s1", "factory": 1}])

    assert res.status_code == 200, res.get_json()
    sd = sd_of(oid)
    second = resolve_final_drawing_files(sd)[1]
    assert second["key"] == key(oid, "s1-v2") and last_transfer(sd).get("hotfix") is True   # 도면도 바뀌었다
    assert sheet_factory(sd, second) == 1 and "s1" not in sd["drawing_factory"]["sheets"]
    [event] = _events(oid)
    assert [(c["sheet_id"], c["from"], c["to"]) for c in event.payload["changes"]] == [("s1", 2, 1)]
    assert event.payload["stage"] == "CONSTRUCTION" and event.payload["hotfix"] is True
    assert _audits(oid, SHEET_FACTORY_EVENT) == 1


def test_uploaded_file_is_picked_by_its_new_key(client, quiet, team):
    oid = make_order(assignees=(team.drawer.id,), manual=(2,))
    old = manual_key(oid, "up2")
    patch(oid, drawing_factory={"sheets": {}, "files": {old: 2}})
    login(client, team.drawer)
    new = manual_key(oid, "up2-fixed")

    res = send(client, "drawing", oid, manual=[{"key": new, "filename": "up2-fixed.pdf", "replace_of": old}],
               sheet_factories=[{"key": new, "factory": 1}])

    assert res.status_code == 200, res.get_json()
    sd = sd_of(oid)
    third = resolve_final_drawing_files(sd)[2]
    assert third["key"] == new and sheet_factory(sd, third) == 1     # 이어받은 2공장을 같은 요청에서 1공장으로
    [event] = _events(oid)
    assert [(c["from"], c["to"]) for c in event.payload["changes"]] == [(2, 1)]


@pytest.mark.parametrize("value", [None, []])
def test_no_value_is_the_same_as_today(client, quiet, team, value):
    oid = make_order(stage="CONSTRUCTION", assignees=(team.drawer.id,))
    patch(oid, drawing_factory={"sheets": {"s1": 2}, "files": {}})
    login(client, team.drawer)
    body = {} if value is None else {"sheet_factories": value}

    res = send(client, "drawing", oid, "s1", ack_order_made=True, **body)

    assert res.status_code == 200, res.get_json()
    sd = sd_of(oid)
    assert sheet_factory(sd, resolve_final_drawing_files(sd)[1]) == 2    # 공장은 그대로(같은 시트 새 판이 이어받음)
    assert _events(oid) == [] and _audits(oid, SHEET_FACTORY_EVENT) == 0


def test_same_value_writes_no_factory_trace(client, quiet, team):
    oid = make_order(assignees=(team.drawer.id,))
    patch(oid, drawing_factory={"sheets": {"s1": 2}, "files": {}})
    login(client, team.drawer)

    res = send(client, "drawing", oid, "s1", sheet_factories=[{"sheet_id": "s1", "factory": 2}])

    assert res.status_code == 200, res.get_json()
    assert _events(oid) == [] and _audits(oid, SHEET_FACTORY_EVENT) == 0


@pytest.mark.parametrize("moved", ["other", "replaced"])
def test_started_sheet_is_refused_and_nothing_changes(client, quiet, team, moved):
    oid = make_order(assignees=(team.drawer.id,))
    target = "s2" if moved == "other" else "s1"
    put_mark(oid, key(oid, target), "cut", "DONE", sheet_id=target)
    login(client, team.drawer)
    before = sd_of(oid)

    res = send(client, "drawing", oid, "s1", ack_worked=["sheet:s1"], sheet_factories=[{"sheet_id": target, "factory": 2}])

    assert res.status_code == 409 and _code(res) == "SHEET_HAS_WORK", res.get_json()
    after = sd_of(oid)
    assert after["drawing_current_files"] == before["drawing_current_files"]       # 도면도 안 바뀜
    assert after["drawing_transfer_history"] == before["drawing_transfer_history"]
    assert "drawing_factory" not in after and _events(oid) == []
    assert _audits(oid, SHEET_FACTORY_REFUSED) == 1                                # 거절 감사 한 줄만


def test_bad_shape_is_400_and_nothing_is_written(client, quiet, team):
    oid = make_order(assignees=(team.drawer.id,))
    login(client, team.drawer)
    before = sd_of(oid)["drawing_transfer_history"]

    res = send(client, "drawing", oid, "s1", sheet_factories=[{"sheet_id": "s1", "factory": 3}])

    assert res.status_code == 400 and _code(res) == "BAD_REQUEST", res.get_json()
    assert sd_of(oid)["drawing_transfer_history"] == before


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM"])
def test_value_is_ignored_outside_hotfix(client, quiet, team, stage):
    oid = make_order(stage=stage, assignees=(team.drawer.id,))
    patch(oid, drawing_factory={"sheets": {"s1": 2}, "files": {}})
    login(client, team.drawer)

    res = send(client, "drawing", oid, "s1", sheet_factories=[{"sheet_id": "s1", "factory": 1}])

    assert res.status_code == 200, res.get_json()
    assert sd_of(oid)["drawing_factory"]["sheets"] == {"s1": 2} and _events(oid) == []
