"""차수 열기 · 시트 잠금 · 알림 받는 사람을 옛 함수와 새 함수에 똑같이 시키고 견준다."""

from __future__ import annotations

import copy
import itertools
import re
from types import SimpleNamespace
from typing import Any

import pytest

import app as _app  # noqa: F401 — 앱을 먼저 불러와야 순환 없이 열린다
from db import db_session
from foms.areas.drawing_as.service import drawing as new_rules
from foms.areas.drawing_as.service import drawing_notify as new_notify
from foms.services.orders import as_drawing as old_rules
from foms.services.orders import as_drawing_notify as old_notify
from models import Notification, NotificationEvent, NotificationUserState, Order
from tests.support.drawing_fix_transfer_seed import make_user

NOW = "2026-12-01T00:00:00"


def _outcome(module: Any, run: Any) -> list[Any]:
    """답을, 거절하면 거절한 값을 돌려준다."""
    try:
        return ["답", run()]
    except module.ASDrawingError as exc:
        return ["거절", exc.code, str(exc), exc.status]


def _round(rid: str, status: str) -> dict[str, Any]:
    return {"round_id": rid, "no": 1, "status": status, "history": []}


OPEN_CASES: dict[str, tuple[Any, dict[str, Any], str]] = {
    "처음": ({}, {}, "답"),
    "차수 자리가 틀린 꼴": ({"as_drawing": "글"}, {}, "답"),
    "차수 목록이 틀린 꼴": ({"as_drawing": {"rounds": "글", "남": 1}}, {}, "답"),
    "그만둔 차수 뒤": ({"as_drawing": {"rounds": [_round("r1", "CONFIRMED"), _round("r2", "CANCELLED"), 3]}}, {}, "답"),
    "도면팀 시작": ({}, {"source": "DRAWING_FIRST", "status": "IN_PROGRESS", "registered_as": True}, "답"),
    "긴 메모와 이름 없음": ({}, {"memo": " 가" * 2000, "actor_name": None, "actor_id": None}, "답"),
    "모르는 시작 방법": ({}, {"source": "X", "status": "X"}, "거절"),
    "모르는 처음 상태": ({}, {"status": "CONFIRMED"}, "거절"),
    "이미 열림": ({"as_drawing": {"current_round_id": "r1", "rounds": [_round("r1", "RETURNED")]}}, {}, "거절"),
}


@pytest.mark.parametrize(("sd", "change", "kind"), OPEN_CASES.values(), ids=OPEN_CASES)
def test_open_round_is_the_same(sd, change, kind):
    """새 차수와 고친 주문이 키 차례까지 같다."""
    seen = []
    for module in (old_rules, new_rules):
        mine = copy.deepcopy(sd)
        given = {"source": "AS_REQUEST", "status": "WAITING", "memo": " 문짝 ", "actor_id": 7, "actor_name": "이영업",
                 "now_iso": NOW, "cycle_id": "c1", **change}
        result = _outcome(module, lambda: module.open_round(mine, **given))
        if result[0] == "답":
            assert result[1] is mine["as_drawing"]["rounds"][-1]
        seen.append(re.sub(r"asd_[0-9a-f]{12}", "<차수>", repr([result, mine])))
    assert seen[0].startswith(f"[['{kind}'")
    assert seen[1] == seen[0]


SAVED = [{"id": "s1", "v": 1}, {"id": "s2", "v": 1, "as_round_id": "r0"}, {"id": "s3", "v": 1, "as_round_id": "r1"},
         {"v": "번호 없음"}, "글"]
INCOMING: dict[str, Any] = {
    "그대로": SAVED,
    "모두 고침": [{"id": "s3", "v": 2, "as_round_id": "r1"}, {"id": "s2", "v": 2}, {"id": "s1", "v": 2}],
    "새 시트": [*SAVED, {"id": "n1", "as_round_id": "r9"}, {"id": "n2"}, {"v": "번호 없음"}],
    "표시를 바꿔 보냄": [{"id": "s1", "v": 1, "as_round_id": "r1"}, {"id": "s3", "v": 1}],
    "표시를 비워 보냄": [{"id": "s1", "v": 1, "as_round_id": None}],
    "빈 목록": [],
    "목록이 아님": "글",
}


@pytest.mark.parametrize("stage", ["DRAWING", "COMPLETED"])
@pytest.mark.parametrize("status", [None, "WAITING", "IN_PROGRESS", "CONFIRMED"])
@pytest.mark.parametrize("saved", [SAVED, SAVED[:2], None], ids=["AS 시트 있음", "AS 시트 없음", "저장 없음"])
@pytest.mark.parametrize("incoming", INCOMING.values(), ids=INCOMING)
def test_sheet_lock_is_the_same(stage, status, saved, incoming):
    """저장할 시트 · 보고 · 차수 상태가 같고, 받은 목록은 고치지 않는다."""
    seen = []
    for module in (old_rules, new_rules):
        order = SimpleNamespace(structured_data={"workflow": {"stage": stage}}, erp_stage_code=stage, status=stage)
        sd = {"as_drawing": {"current_round_id": "r1", "rounds": [_round("r1", status)]}} if status else {}
        mine, sent = copy.deepcopy(saved), copy.deepcopy(incoming)
        sheets, report = module.apply_sheet_lock(order, sd, mine, sent, actor_id=7, actor_name="김도면", now_iso=NOW)
        kept = [any(s is x for x in [*(mine or []), *sent]) for s in sheets]
        seen.append(repr([sheets, report, sd, kept]))
        assert (mine, sent) == (saved, incoming)
    assert seen[1] == seen[0]


SHEET_BOOKS: dict[str, Any] = {
    "여러 꼴이 섞임": {"drawing_wizard": {"sheets": [
        {"id": "s1", "as_round_id": "r1"}, {"id": 7, "as_round_id": "r1"}, {"id": "s2", "as_round_id": "r2"},
        {"id": "s3"}, {"id": "s4", "as_round_id": ""}, {"as_round_id": "r1"}, {"id": "", "as_round_id": "r1"}, "글", None]}},
    "시트가 목록이 아님": {"drawing_wizard": {"sheets": {"id": "s1", "as_round_id": "r1"}}},
    "시트가 글": {"drawing_wizard": {"sheets": "글"}},
    "마법사 칸이 목록": {"drawing_wizard": [{"id": "s1"}]},
    "마법사 칸 없음": {},
    "주문 문서가 없음": None,
}


@pytest.mark.parametrize("sd", SHEET_BOOKS.values(), ids=SHEET_BOOKS)
def test_round_sheets_are_the_same(sd):
    """차수의 시트 번호와 AS 시트 번호를 같은 규칙으로 고른다."""
    old, new = ([[m.round_sheet_ids(sd, r) for r in ("r1", "r2", "", None)], m.as_sheet_ids(sd)]
                for m in (old_rules, new_rules))
    assert new == old
    if sd is SHEET_BOOKS["여러 꼴이 섞임"]:
        assert new[0][0] == ["s1", "7"] and new[1] == {"s1", "7", "s2"}


KINDS = ["request", "registered", "transfer", "revision", "confirm"]
TARGETS = {"없음": None, "담당 영업": (None, "이영업", None), "영업팀": ("SALES", None, None), "씨에스": ("CS", None, "ADMIN")}


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("actor", ["drawer", "nobody"])
def test_notices_are_the_same(app, caplog, kind, actor):
    """담당 · 연 사람 · 영업 쪽 수신이 어떻게 섞여도 알림과 받는 사람이 같다."""
    people = {n: make_user(n, team=t) for n, t in
              (("drawer", "DRAWING"), ("other", "DRAWING"), ("이영업", "SALES"), ("cs", "CS"))}
    drawer, other = people["drawer"].id, people["other"].id
    who = people.get(actor)
    caplog.set_level("INFO")
    combos = itertools.product([[], [drawer], [other, drawer, other, "글", 0, -1]], [None, drawer, other, "글"],
                               TARGETS.values())
    for assigned, opener, target in combos:
        order = Order(received_date="2026-12-01", customer_name="CLAUDE-TEST-손님", phone="", address="", product="",
                      status="COMPLETED", structured_data={"assignments": {"drawing_assignee_user_ids": assigned}})
        db_session.add(order)
        db_session.commit()
        seen = []
        for module in (old_notify, new_notify):
            caplog.clear()
            rows = _sent(module, order, kind, who, opener, target)
            seen.append([rows, [m for m in caplog.messages if "[AS_DRAWING]" in m]])
        assert seen[1] == seen[0], (assigned, opener, target)


def _sent(module: Any, order: Order, kind: str, who: Any, opener: Any, target: Any) -> list[Any]:
    """한쪽으로 알리고, 남은 알림과 받는 사람을 모은 뒤 되돌린다."""
    made = module.notify_as_drawing(db_session, order, kind, round_no=2, actor=who, text=" 첫 줄 \n\n둘째 줄" * 30,
                                    opener_id=opener, sales_target=target)
    columns = [c.key for c in Notification.__table__.columns if c.key not in ("id", "created_at", "updated_at")]
    rows = [[{c: getattr(n, c) for c in columns},
             sorted((s.user_id, s.recipient_source) for s in db_session.query(NotificationUserState)
                    .filter_by(notification_id=n.id)),
             sorted((e.recipient_user_id, e.actor_user_id or 0, str(e.event_type)) for e in
                    db_session.query(NotificationEvent).filter_by(notification_id=n.id))]
            for n in db_session.query(Notification).filter_by(order_id=order.id).order_by(Notification.id)]
    assert len(made) == len(rows)
    db_session.rollback()
    return rows


@pytest.mark.parametrize("sd", [None, {}, {"parties": "글"}, {"parties": {"customer": "글"}},
                                {"parties": {"customer": {"name": " CLAUDE-TEST-다른 이름 "}}}], ids=repr)
@pytest.mark.parametrize("name", ["CLAUDE-TEST-손님", ""])
def test_notice_names_the_customer_the_same(app, sd, name):
    """손님 이름을 어디서 읽는지와, 이름이 없을 때의 글이 같다."""
    make_user("drawer", team="DRAWING")
    order = Order(received_date="2026-12-01", customer_name=name, phone="", address="", product="",
                  status="COMPLETED", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    old, new = (_sent(module, order, "request", None, None, None) for module in (old_notify, new_notify))
    assert old
    assert new == old


def test_unknown_notice_kind_is_refused():
    """모르는 종류는 두 쪽 모두 같은 글로 막는다."""
    words = []
    for module in (old_notify, new_notify):
        with pytest.raises(ValueError) as stop:
            module.notify_as_drawing(None, None, "없는 종류", round_no=1, actor=None)
        words.append(str(stop.value))
    assert words[0] == words[1]


@pytest.mark.parametrize("broken", [False, True], ids=["줄 세움", "줄 세우다 넘어짐"])
def test_phone_push_is_the_same(monkeypatch, caplog, broken):
    """폰으로 가는 유형만, 번호가 있을 때만, 받은 세션으로 줄 세우고 실패는 기록만 남긴다."""
    types = [*(old_notify.PUSH_TYPES.get(kind, old_notify.NOTIFICATION_TYPE) for kind in KINDS), None]
    notices = [SimpleNamespace(id=i, notification_type=kind) for i, kind in enumerate([types[0], *types])]
    session, seen = object(), []
    for module in (old_notify, new_notify):
        calls: list[Any] = []

        def push(notification_id: int, calls: list[Any] = calls, **rest: Any) -> None:
            calls.append((notification_id, rest))
            if broken:
                raise RuntimeError("줄이 막힘")

        monkeypatch.setattr(module, "enqueue_push_for_notification", push)
        caplog.clear()
        module.enqueue_as_drawing_push(session, notices)
        module.enqueue_as_drawing_push(session, None)
        seen.append([calls, caplog.messages[:]])
    assert [rest for _id, rest in seen[0][0]] == [{"db": session}] * 3
    assert seen[1] == seen[0]
