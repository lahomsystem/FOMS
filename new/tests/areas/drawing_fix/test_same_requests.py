"""공장이 보내는 도면 수정 요청의 규칙(누가 · 어느 도면 · 적는 모양 · 글)을 옛것과 새것에 똑같이 물어 견준다."""

from __future__ import annotations

import itertools
import uuid
from typing import Any

import pytest

import foms.areas.drawing_fix.service.requests as new
import foms.services.orders.drawing_fix_requests as old
from tests.areas.drawing_fix.same_call import ASKERS, AT, PEOPLE, UPLOADED, ask, drawing, order_of, person, same, sheets_of

FIXING = {"fixing": {"sheet:s0": {"no": 1, "by_name": "홍길동", "at": AT}}}
ODD_DATA = [None, [], "글", {}, {"drawing_current_files": None}, {"drawing_current_files": [None, "글", {"filename": "이름만"}]}]
STAGES = ["DRAWING", "CONFIRM", "PRODUCTION", "생산", "CONSTRUCTION", "COMPLETED", "", None]


@pytest.mark.parametrize("name", PEOPLE)
@pytest.mark.parametrize("second", [(), ("s1",), ("s0", "s1")], ids=len)
def test_who_may_ask_for_which_drawing(name: str, second: tuple[str, ...]) -> None:
    """관리자는 모든 도면, 반장과 파트 계정은 자기 공장 도면만 요청한다."""
    user, sd = person(name), sheets_of(second=second)
    assert same(old, new, "can_request_people", user) is (name in ASKERS)
    allowed = [same(old, new, "can_request_entry", user, sd, entry) for entry in sd["drawing_current_files"]]
    mine = {"lead2": 2, "cutter2": 2}.get(name, 1)
    assert allowed == [name == "admin" or (name in ASKERS and (2 if f"s{i}" in second else 1) == mine) for i in range(3)]
    assert same(old, new, "has_requestable_drawing", user, sd) is any(allowed)
    for count in range(4):
        for picked in itertools.combinations(sd["drawing_current_files"], count):
            same(old, new, "forbidden_message", user, sd, list(picked))
            for stage in STAGES:
                order = order_of({**sd, "workflow": {"stage": stage}}, stage or "")
                same(old, new, "can_request_drawing_fix", user, order, list(picked))
            assert same(old, new, "can_request_drawing_fix", user, order_of(sd), list(picked)) is (
                name in ASKERS and all(ok for ok, entry in zip(allowed, sd["drawing_current_files"]) if entry in picked))
    assert same(old, new, "can_request_drawing_fix", user, None, []) is False


@pytest.mark.parametrize("name", PEOPLE)
@pytest.mark.parametrize("sd", ODD_DATA, ids=str)
def test_broken_order_data(name: str, sd: Any) -> None:
    """주문 자료가 비었거나 모양이 깨졌어도 같은 답을 한다."""
    user = person(name)
    for call in ("has_requestable_drawing", "requestable_entries"):
        assert not same(old, new, call, user, sd)
    for entry in ({}, {"key": None}, drawing("s0"), UPLOADED):
        same(old, new, "can_request_entry", user, sd, entry)
        same(old, new, "entry_block", sd, entry)


BLOCKS = {
    "none": {},
    "fixing": {"drawing_fix": FIXING},
    "asked": {"drawing_fix": {"requests": [ask()]}},
    "asked_done": {"drawing_fix": {"requests": [ask(state="done")]}},
    "half_done": {"drawing_fix": {"requests": [ask(targets=("sheet:s0", "sheet:s1"), numbers=(1, 2), resolved=["sheet:s0"])]}},
    "returned": {"drawing_status": "RETURNED"},
    "odd": {"drawing_fix": "글"},
}


@pytest.mark.parametrize("block", BLOCKS)
@pytest.mark.parametrize("stage", ["CONFIRM", "PRODUCTION", "CONSTRUCTION"])
def test_drawings_left_to_ask(block: str, stage: str) -> None:
    """이미 막힌 도면은 고르는 목록에서 빠진다. 마법사 도면은 시트로, 직접 올린 파일은 저장 이름으로 가리킨다."""
    sd = sheets_of(stage=stage, **BLOCKS[block])
    stopped = [same(old, new, "entry_block", sd, entry) is not None for entry in sd["drawing_current_files"]]
    for name in PEOPLE:
        rows = same(old, new, "requestable_entries", person(name), sd)
        if name == "admin":
            assert [row["no"] for row in rows] == [no for no, stop in enumerate(stopped, 1) if not stop]
            assert all(("key" in row) is (row["no"] == 3) for row in rows)
    if stage == "PRODUCTION":
        assert stopped == {"fixing": [True, False, False], "asked": [False, True, False], "half_done": [False, True, False],
                           "returned": [True] * 3}.get(block, [False] * 3)


def test_board_choices() -> None:
    """도면 판은 생산 단계 주문만 싣는다. 요청할 수 없는 사람에게는 비어 있다."""
    rows = [{"id": str(no), "raw_stage": stage, "structured_data": sd} for no, (stage, sd) in enumerate(
        itertools.product(STAGES, (None, {}, sheets_of(), sheets_of(drawing_fix=FIXING))))]
    for name in PEOPLE:
        found = same(old, new, "board_request_options", person(name), rows)
        assert set(found) == (set(range(8, 16)) if name in ASKERS else set())
    assert same(old, new, "board_request_options", person("admin"), []) == {}


def test_request_number(monkeypatch: Any) -> None:
    """중복 막이 번호가 있으면 사람마다 늘 같은 번호, 없으면 새 번호다."""
    monkeypatch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=19 << 100))
    seen = [same(old, new, "request_id", who, idem) for who in (None, 3, 4, "3") for idem in (None, "", "k1", "k2", "한글" * 50)]
    assert all(rid.startswith("fr_") and len(rid) == 15 for rid in seen)
    assert len(set(seen)) == 1 + 3 * 3


@pytest.mark.parametrize("files", [[], [{"key": "a", "filename": "가.jpg", "view_url": "/x"}], [{"key": "a"}], [None],
                                   [{"filename": "나", "key": "b"}] * 3], ids=str)
def test_photo_rows(files: list[Any]) -> None:
    """사진은 저장 이름과 파일 이름만 남긴다. 칸이 빠졌으면 똑같이 멈춘다."""
    same(old, new, "photo_rows", files)


@pytest.mark.parametrize("table", [None, "글", {}, {"requests": None, "log": None}, {"requests": [ask("fr_0")], "fixing": {"sheet:s0": {}}},
                                   {"log": ["글", *({"act": str(i)} for i in range(49))]}, {"log": [{"act": str(i)} for i in range(50)]}],
                         ids=["none", "text", "empty", "nulls", "one", "log49", "log50"])
@pytest.mark.parametrize("pen", [None, {}, {"key": "펜", "filename": "펜.png", "by": "홍길동", "at": AT, "drawing_no": 2}], ids=["none", "empty", "pen"])
def test_writing_a_request(table: Any, pen: Any) -> None:
    """요청 한 줄과 기록 한 줄이 칸의 차례까지 같다. 공장은 고른 첫 도면을 따르고, 기록은 쉰 줄까지만 남는다."""
    sd = sheets_of(**({} if table is None else {"drawing_fix": table}))
    files = sd["drawing_current_files"]
    for picked in ([(1, files[0])], [(2, files[1]), (3, files[2])], [(3, files[2]), (2, files[1])], []):
        options = {"rid": "fr_new", "note": "사유", "photos": [{"key": "a", "filename": "가"}], "by_name": "이영희", "at": AT, "pen": pen}
        for user_id in (None, 3):
            written = same(old, new, "add_request", sd, picked, user_id=user_id, **options)
            if picked:
                assert written["factory"] == (2 if picked[0][0] == 2 else 1) and ("pen" in written) is bool(pen)
    kept = {**sd}
    new.add_request(kept, [(1, files[0])], user_id=3, **options)
    assert kept["drawing_fix"]["requests"][-1]["id"] == "fr_new" and len(kept["drawing_fix"]["log"]) <= 50


def test_words() -> None:
    """알림과 창에 보이는 글이 같다."""
    for numbers in ([], [1], [2, 3], [10, 11, 12]):
        same(old, new, "reject_body", numbers)
        for note in ("", "깊이 600"):
            same(old, new, "reject_detail", numbers, note)
            for customer in ("", "CLAUDE-TEST-고객"):
                same(old, new, "request_message", 7, customer, numbers, note)
                same(old, new, "reject_message", 7, customer, numbers, note)
    assert "대상" not in new.request_message(7, "", [], "깊이") and new.reject_detail([2], "") == "도면 2"
